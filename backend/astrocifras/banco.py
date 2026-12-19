"""Histórico das cifras (SQLite). A cifra é guardada inteira em JSON: quem lê é sempre a tela toda.

O SQLite é a fonte do app; a conta (Firestore) é cópia. Toda gravação local entra na `nuvem_fila`, e o que vem
da conta entra por `aplicar_remoto`, sem voltar para a fila. Apagar deixa lápide, para o apagado não voltar da
conta na próxima descida.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Callable

from .modelos import Cifra


class Banco:
    def __init__(self, caminho: Path):
        # A fila grava de outra thread; uma conexão só, protegida por trava, basta para um usuário.
        self._con = sqlite3.connect(str(caminho), check_same_thread=False)
        self._trava = threading.Lock()
        with self._trava:
            self._con.execute(
                """CREATE TABLE IF NOT EXISTS cifras (
                    video_id TEXT PRIMARY KEY, titulo TEXT NOT NULL, url TEXT NOT NULL,
                    dados TEXT NOT NULL, criado_em REAL NOT NULL, editado_em REAL)"""
            )
            self._con.execute(
                """CREATE TABLE IF NOT EXISTS dedilhados (
                    video_id TEXT PRIMARY KEY, estado TEXT NOT NULL, dados TEXT, mensagem TEXT,
                    criado_em REAL NOT NULL)"""
            )
            self._con.executescript(
                """CREATE TABLE IF NOT EXISTS preferencias (
                       video_id TEXT PRIMARY KEY, dados TEXT NOT NULL, alterado_em REAL NOT NULL);
                   CREATE TABLE IF NOT EXISTS nuvem_fila (colecao TEXT NOT NULL, doc_id TEXT NOT NULL,
                       PRIMARY KEY (colecao, doc_id));
                   CREATE TABLE IF NOT EXISTS lapides (colecao TEXT NOT NULL, doc_id TEXT NOT NULL,
                       alterado_em REAL NOT NULL, PRIMARY KEY (colecao, doc_id));
                   CREATE TABLE IF NOT EXISTS config (chave TEXT PRIMARY KEY, valor TEXT NOT NULL);"""
            )
            self._con.commit()
        self.mudancas_remotas = 0  # a tela recarrega a lista quando isso muda
        self.ao_mudar: Callable[[], None] | None = None  # a nuvem acorda e sobe logo depois da gravação

    # --- fila da nuvem -------------------------------------------------------------------------------------

    def _enfileirar(self, colecao: str, doc_id: str) -> None:
        self._con.execute("INSERT OR IGNORE INTO nuvem_fila VALUES (?, ?)", (colecao, doc_id))
        if self.ao_mudar:
            self.ao_mudar()

    def fila(self) -> list[tuple[str, str]]:
        with self._trava:
            return [tuple(l) for l in self._con.execute("SELECT colecao, doc_id FROM nuvem_fila ORDER BY 1, 2")]

    def tirar_da_fila(self, colecao: str, doc_id: str) -> None:
        with self._trava:
            self._con.execute("DELETE FROM nuvem_fila WHERE colecao = ? AND doc_id = ?", (colecao, doc_id))
            self._con.commit()

    def enfileirar_tudo(self) -> None:
        """Ao entrar na conta: tudo o que está nesta máquina sobe."""
        with self._trava:
            self._con.executescript(
                """INSERT OR IGNORE INTO nuvem_fila SELECT 'cifras', video_id FROM cifras;
                   INSERT OR IGNORE INTO nuvem_fila SELECT 'dedilhados', video_id FROM dedilhados WHERE estado = 'pronto';
                   INSERT OR IGNORE INTO nuvem_fila SELECT 'preferencias', video_id FROM preferencias;
                   INSERT OR IGNORE INTO nuvem_fila SELECT colecao, doc_id FROM lapides;"""
            )
            self._con.commit()

    def config(self, chave: str, valor=...):
        """Lê (sem valor) ou grava (None apaga) uma configuração em JSON."""
        with self._trava:
            if valor is ...:
                linha = self._con.execute("SELECT valor FROM config WHERE chave = ?", (chave,)).fetchone()
                return json.loads(linha[0]) if linha else None
            if valor is None:
                self._con.execute("DELETE FROM config WHERE chave = ?", (chave,))
            else:
                self._con.execute(
                    "INSERT INTO config VALUES (?, ?) ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor",
                    (chave, json.dumps(valor)),
                )
            self._con.commit()

    def _alterado_local(self, colecao: str, doc_id: str) -> float:
        consultas = {
            "cifras": "SELECT COALESCE(editado_em, criado_em) FROM cifras WHERE video_id = ?",
            "dedilhados": "SELECT criado_em FROM dedilhados WHERE video_id = ? AND estado = 'pronto'",
            "preferencias": "SELECT alterado_em FROM preferencias WHERE video_id = ?",
        }
        linha = self._con.execute(consultas[colecao], (doc_id,)).fetchone()
        lapide = self._con.execute(
            "SELECT alterado_em FROM lapides WHERE colecao = ? AND doc_id = ?", (colecao, doc_id)
        ).fetchone()
        return max(linha[0] if linha else 0.0, lapide[0] if lapide else 0.0)

    def documento(self, colecao: str, doc_id: str) -> dict | None:
        """O que sobe para a conta: {dados, alterado_em, apagado}."""
        with self._trava:
            if colecao == "cifras":
                linha = self._con.execute(
                    "SELECT dados, criado_em, editado_em FROM cifras WHERE video_id = ?", (doc_id,)
                ).fetchone()
                dados = {"cifra": json.loads(linha[0]), "criado_em": linha[1], "editado_em": linha[2]} if linha else None
            elif colecao == "dedilhados":
                linha = self._con.execute(
                    "SELECT dados, criado_em FROM dedilhados WHERE video_id = ? AND estado = 'pronto'", (doc_id,)
                ).fetchone()
                dados = {"base": json.loads(linha[0]), "criado_em": linha[1]} if linha else None
            elif colecao == "preferencias":
                linha = self._con.execute("SELECT dados FROM preferencias WHERE video_id = ?", (doc_id,)).fetchone()
                dados = json.loads(linha[0]) if linha else None
            else:
                return None
            alterado = self._alterado_local(colecao, doc_id)
        if dados is None and not alterado:
            return None
        return {"dados": dados, "alterado_em": alterado, "apagado": dados is None}

    def aplicar_remoto(self, colecao: str, doc_id: str, dados: dict | None, alterado_em: float) -> bool:
        """Aplica o que veio da conta, se for mais novo que o daqui. Não volta para a fila."""
        with self._trava:
            if alterado_em <= self._alterado_local(colecao, doc_id):
                return False
            if dados is None:
                tabela = {"cifras": "cifras", "dedilhados": "dedilhados", "preferencias": "preferencias"}[colecao]
                self._con.execute(f"DELETE FROM {tabela} WHERE video_id = ?", (doc_id,))
                self._con.execute(
                    "INSERT OR REPLACE INTO lapides VALUES (?, ?, ?)", (colecao, doc_id, alterado_em)
                )
            elif colecao == "cifras":
                cifra = Cifra.from_dict(dados["cifra"])
                self._con.execute(
                    """INSERT INTO cifras (video_id, titulo, url, dados, criado_em, editado_em) VALUES (?, ?, ?, ?, ?, ?)
                       ON CONFLICT(video_id) DO UPDATE SET titulo=excluded.titulo, url=excluded.url,
                       dados=excluded.dados, criado_em=excluded.criado_em, editado_em=excluded.editado_em""",
                    (doc_id, cifra.titulo, cifra.url, json.dumps(cifra.to_dict(), ensure_ascii=False),
                     dados["criado_em"], dados.get("editado_em")),
                )
            elif colecao == "dedilhados":
                self._con.execute(
                    """INSERT INTO dedilhados (video_id, estado, dados, mensagem, criado_em) VALUES (?, 'pronto', ?, NULL, ?)
                       ON CONFLICT(video_id) DO UPDATE SET estado='pronto', dados=excluded.dados, mensagem=NULL,
                       criado_em=excluded.criado_em""",
                    (doc_id, json.dumps(dados["base"]), dados["criado_em"]),
                )
            elif colecao == "preferencias":
                self._con.execute(
                    "INSERT OR REPLACE INTO preferencias VALUES (?, ?, ?)", (doc_id, json.dumps(dados), alterado_em)
                )
            if dados is not None:
                self._con.execute("DELETE FROM lapides WHERE colecao = ? AND doc_id = ?", (colecao, doc_id))
            self._con.commit()
        self.mudancas_remotas += 1
        return True

    # --- preferências de cada música (tom e capotraste) ----------------------------------------------------

    def preferencias(self, video_id: str) -> dict | None:
        with self._trava:
            linha = self._con.execute("SELECT dados FROM preferencias WHERE video_id = ?", (video_id,)).fetchone()
        return json.loads(linha[0]) if linha else None

    def salvar_preferencias(self, video_id: str, dados: dict) -> None:
        with self._trava:
            self._con.execute(
                "INSERT OR REPLACE INTO preferencias VALUES (?, ?, ?)", (video_id, json.dumps(dados), time.time())
            )
            self._con.execute("DELETE FROM lapides WHERE colecao = 'preferencias' AND doc_id = ?", (video_id,))
            self._enfileirar("preferencias", video_id)
            self._con.commit()

    # --- cifras e dedilhados -------------------------------------------------------------------------------

    def salvar_dedilhado(self, video_id: str, dados: dict) -> None:
        self._gravar_dedilhado(video_id, "pronto", json.dumps(dados), None)

    def erro_dedilhado(self, video_id: str, mensagem: str) -> None:
        self._gravar_dedilhado(video_id, "erro", None, mensagem)

    def _gravar_dedilhado(self, video_id, estado, dados, mensagem) -> None:
        with self._trava:
            self._con.execute(
                """INSERT INTO dedilhados (video_id, estado, dados, mensagem, criado_em) VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(video_id) DO UPDATE SET estado=excluded.estado, dados=excluded.dados,
                   mensagem=excluded.mensagem, criado_em=excluded.criado_em""",
                (video_id, estado, dados, mensagem, time.time()),
            )
            if estado == "pronto":  # o erro é desta máquina: não vai para a conta
                self._con.execute("DELETE FROM lapides WHERE colecao = 'dedilhados' AND doc_id = ?", (video_id,))
                self._enfileirar("dedilhados", video_id)
            self._con.commit()

    def obter_dedilhado(self, video_id: str) -> tuple[str, dict | None, str | None] | None:
        with self._trava:
            linha = self._con.execute(
                "SELECT estado, dados, mensagem FROM dedilhados WHERE video_id = ?", (video_id,)
            ).fetchone()
        if not linha:
            return None
        return linha[0], json.loads(linha[1]) if linha[1] else None, linha[2]

    def salvar(self, cifra: Cifra) -> None:
        with self._trava:
            self._con.execute(
                """INSERT INTO cifras (video_id, titulo, url, dados, criado_em) VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(video_id) DO UPDATE SET titulo=excluded.titulo, url=excluded.url,
                   dados=excluded.dados, criado_em=excluded.criado_em, editado_em=NULL""",
                (cifra.video_id, cifra.titulo, cifra.url, json.dumps(cifra.to_dict(), ensure_ascii=False), time.time()),
            )
            self._con.execute("DELETE FROM lapides WHERE colecao = 'cifras' AND doc_id = ?", (cifra.video_id,))
            self._enfileirar("cifras", cifra.video_id)
            self._con.commit()

    def obter(self, video_id: str) -> Cifra | None:
        with self._trava:
            linha = self._con.execute("SELECT dados FROM cifras WHERE video_id = ?", (video_id,)).fetchone()
        return Cifra.from_dict(json.loads(linha[0])) if linha else None

    def listar(self) -> list[dict]:
        with self._trava:
            linhas = self._con.execute(
                "SELECT video_id, titulo, dados, criado_em FROM cifras ORDER BY COALESCE(editado_em, criado_em) DESC"
            ).fetchall()
        return [
            {"video_id": v, "titulo": t, "tom": json.loads(d).get("tom", ""), "criado_em": c}
            for v, t, d, c in linhas
        ]

    def editar(self, cifra: Cifra) -> bool:
        with self._trava:
            cur = self._con.execute(
                "UPDATE cifras SET titulo = ?, dados = ?, editado_em = ? WHERE video_id = ?",
                (cifra.titulo, json.dumps(cifra.to_dict(), ensure_ascii=False), time.time(), cifra.video_id),
            )
            if cur.rowcount:
                self._enfileirar("cifras", cifra.video_id)
            self._con.commit()
        return cur.rowcount > 0

    def apagar(self, video_id: str) -> bool:
        agora = time.time()
        with self._trava:
            self._con.execute("DELETE FROM dedilhados WHERE video_id = ?", (video_id,))
            self._con.execute("DELETE FROM preferencias WHERE video_id = ?", (video_id,))
            cur = self._con.execute("DELETE FROM cifras WHERE video_id = ?", (video_id,))
            if cur.rowcount:
                for colecao in ("cifras", "dedilhados", "preferencias"):
                    self._con.execute("INSERT OR REPLACE INTO lapides VALUES (?, ?, ?)", (colecao, video_id, agora))
                    self._enfileirar(colecao, video_id)
            self._con.commit()
        return cur.rowcount > 0
