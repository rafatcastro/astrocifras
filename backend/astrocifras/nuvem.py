"""Conta Google (Firebase Auth) e cópia das cifras no Firestore.

Quem fala com o Firebase é o servidor, pela REST, com o token da pessoa: a webview não faz login do Google (o
Google recusa OAuth dentro dela), então o login acontece numa página deste servidor aberta no navegador do sistema,
que devolve os tokens para cá. O SQLite continua sendo a fonte do app; a conta é cópia (ver banco.py).
"""

from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .banco import Banco

COLECOES = ("cifras", "dedilhados", "preferencias")
# (método, url, corpo, cabeçalhos) → (status, resposta em JSON). Injetável: os testes não vão à rede.
Pedir = Callable[[str, str, dict | None, dict], tuple[int, object]]


@dataclass
class ConfigFirebase:
    api_key: str
    project_id: str
    auth_domain: str
    app_id: str

    @classmethod
    def do_ambiente(cls) -> ConfigFirebase | None:
        valores = [os.environ.get(k, "") for k in
                   ("FIREBASE_API_KEY", "FIREBASE_PROJECT_ID", "FIREBASE_AUTH_DOMAIN", "FIREBASE_APP_ID")]
        if not all(valores[:2]):
            return None
        api_key, project_id, auth_domain, app_id = valores
        return cls(api_key, project_id, auth_domain or f"{project_id}.firebaseapp.com", app_id)

    def para_a_pagina(self) -> dict:
        # A configuração web do Firebase é pública por desenho: quem protege os dados são as regras do Firestore.
        return {"apiKey": self.api_key, "authDomain": self.auth_domain, "projectId": self.project_id,
                "appId": self.app_id}


def carregar_env(arquivo: Path) -> None:
    """Lê `CHAVE=valor` de um .env sem sobrescrever o que já está no ambiente."""
    if not arquivo.exists():
        return
    for linha in arquivo.read_text().splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, valor = linha.split("=", 1)
        os.environ.setdefault(chave.strip(), valor.strip().strip('"').strip("'"))


def pedir_http(metodo: str, url: str, corpo: dict | None, cabecalhos: dict) -> tuple[int, object]:
    dados = json.dumps(corpo).encode() if corpo is not None else None
    req = urllib.request.Request(url, data=dados, method=metodo,
                                 headers={"Content-Type": "application/json", **cabecalhos})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"null")
        except ValueError:
            return e.code, None


class ErroNuvem(Exception):
    pass


class Nuvem:
    def __init__(self, banco: Banco, config: ConfigFirebase, pedir: Pedir = pedir_http):
        self.banco = banco
        self.config = config
        self._pedir = pedir
        self._trava = threading.Lock()  # uma sincronização por vez
        self._acordar = threading.Event()
        self.erro: str | None = None
        self.sincronizado_em: float | None = None
        banco.ao_mudar = self._acordar.set

    # --- conta ----------------------------------------------------------------------------------------------

    @property
    def sessao(self) -> dict | None:
        return self.banco.config("nuvem.sessao")

    def entrar(self, id_token: str, refresh_token: str) -> dict:
        """Confere o token no Firebase (não aceita o que a página disse) e guarda a sessão."""
        status, r = self._pedir(
            "POST", f"https://identitytoolkit.googleapis.com/v1/accounts:lookup?key={self.config.api_key}",
            {"idToken": id_token}, {},
        )
        usuarios = r.get("users") if isinstance(r, dict) else None
        if status != 200 or not usuarios:
            raise ErroNuvem("O Google não confirmou o login. Tente entrar de novo.")
        u = usuarios[0]
        anterior = self.sessao
        self.banco.config("nuvem.sessao", {
            "uid": u["localId"], "email": u.get("email", ""), "nome": u.get("displayName", ""),
            "id_token": id_token, "refresh_token": refresh_token, "expira": time.time() + 3300,
        })
        if not anterior or anterior.get("uid") != u["localId"]:
            # Entrando nesta máquina: o que já está aqui sobe para a conta.
            self.banco.enfileirar_tudo()
        self.erro = None
        self._acordar.set()
        return self.sessao

    def sair(self) -> None:
        self.banco.config("nuvem.sessao", None)
        self.erro = None

    def _token(self) -> tuple[str, str]:
        s = self.sessao
        if not s:
            raise ErroNuvem("Sem conta.")
        if s["expira"] > time.time() + 60:
            return s["uid"], s["id_token"]
        status, r = self._pedir(
            "POST", f"https://securetoken.googleapis.com/v1/token?key={self.config.api_key}",
            {"grant_type": "refresh_token", "refresh_token": s["refresh_token"]}, {},
        )
        if status != 200 or not isinstance(r, dict) or "id_token" not in r:
            if status in (400, 401, 403):
                # Refresh token revogado (senha trocada, acesso tirado): sai, e a tela pede para entrar de novo.
                self.sair()
                raise ErroNuvem("A sessão do Google expirou. Entre de novo.")
            raise ErroNuvem("Sem conexão com a conta.")
        s.update(id_token=r["id_token"], refresh_token=r.get("refresh_token", s["refresh_token"]),
                 expira=time.time() + int(r.get("expires_in", 3600)) - 300)
        self.banco.config("nuvem.sessao", s)
        return s["uid"], s["id_token"]

    # --- Firestore ------------------------------------------------------------------------------------------

    @property
    def _raiz(self) -> str:
        return f"projects/{self.config.project_id}/databases/(default)/documents"

    def _firestore(self, metodo: str, caminho: str, corpo: dict) -> object:
        _, token = self._token()
        status, r = self._pedir(metodo, f"https://firestore.googleapis.com/v1/{caminho}", corpo,
                                {"Authorization": f"Bearer {token}"})
        if status != 200:
            mensagem = r.get("error", {}).get("message", "") if isinstance(r, dict) else ""
            raise ErroNuvem(f"O Firestore recusou ({status}). {mensagem}".strip())
        return r

    def subir(self) -> int:
        uid, _ = self._token()
        fila = self.banco.fila()
        for i in range(0, len(fila), 100):
            lote, escritas = fila[i:i + 100], []
            for colecao, doc_id in lote:
                doc = self.banco.documento(colecao, doc_id)
                if doc is None:
                    continue
                escritas.append({
                    "update": {
                        "name": f"{self._raiz}/usuarios/{uid}/{colecao}/{doc_id}",
                        "fields": {
                            "dados": {"stringValue": json.dumps(doc["dados"], ensure_ascii=False)},
                            "alterado_em": {"doubleValue": doc["alterado_em"]},
                            "apagado": {"booleanValue": doc["apagado"]},
                        },
                    },
                    # A descida usa a hora do servidor: o relógio de outra máquina pode estar atrasado.
                    "updateTransforms": [{"fieldPath": "servidor_em", "setToServerValue": "REQUEST_TIME"}],
                })
            if escritas:
                self._firestore("POST", f"{self._raiz}:commit", {"writes": escritas})
            for colecao, doc_id in lote:
                self.banco.tirar_da_fila(colecao, doc_id)
        return len(fila)

    def descer(self) -> int:
        uid, _ = self._token()
        aplicados = 0
        for colecao in COLECOES:
            chave = f"nuvem.marca.{uid}.{colecao}"
            while True:
                marca = self.banco.config(chave)
                consulta: dict = {
                    "from": [{"collectionId": colecao}],
                    "orderBy": [{"field": {"fieldPath": "servidor_em"}}],
                    "limit": 200,
                }
                if marca:
                    consulta["where"] = {"fieldFilter": {
                        "field": {"fieldPath": "servidor_em"}, "op": "GREATER_THAN",
                        "value": {"timestampValue": marca},
                    }}
                r = self._firestore("POST", f"{self._raiz}/usuarios/{uid}:runQuery", {"structuredQuery": consulta})
                docs = [x["document"] for x in (r or []) if isinstance(x, dict) and "document" in x]
                for d in docs:
                    f = d.get("fields", {})
                    doc_id = d["name"].rsplit("/", 1)[-1]
                    alterado = float(f.get("alterado_em", {}).get("doubleValue")
                                     or f.get("alterado_em", {}).get("integerValue") or 0)
                    apagado = f.get("apagado", {}).get("booleanValue", False)
                    dados = None if apagado else json.loads(f.get("dados", {}).get("stringValue", "null"))
                    if not apagado and dados is None:
                        continue
                    if self.banco.aplicar_remoto(colecao, doc_id, dados, alterado):
                        aplicados += 1
                    self.banco.config(chave, f["servidor_em"]["timestampValue"])
                if len(docs) < 200:
                    break
        return aplicados

    def sincronizar(self) -> None:
        if not self.sessao:
            return
        with self._trava:
            try:
                self.subir()
                self.descer()
                self.erro = None
                self.sincronizado_em = time.time()
            except ErroNuvem as e:
                self.erro = str(e)
            except (OSError, ValueError, KeyError) as e:
                self.erro = f"Sem conexão com a conta ({type(e).__name__})."

    def rodar_em_segundo_plano(self) -> None:
        def laco():
            while True:
                self._acordar.wait(60)
                self._acordar.clear()
                time.sleep(1.5)  # junta as gravações seguidas (corrigir a cifra, mexer no capo) num envio só
                self.sincronizar()

        self._acordar.set()
        threading.Thread(target=laco, daemon=True, name="nuvem").start()

    def estado(self) -> dict:
        s = self.sessao
        return {
            "configurada": True,
            "entrou": bool(s),
            "email": s.get("email") if s else None,
            "nome": s.get("nome") if s else None,
            "pendentes": len(self.banco.fila()) if s else 0,
            "erro": self.erro,
            "sincronizado_em": self.sincronizado_em,
        }
