"""Histórico das cifras (SQLite). A cifra é guardada inteira em JSON: quem lê é sempre a tela toda."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path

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
            self._con.commit()

    def salvar(self, cifra: Cifra) -> None:
        with self._trava:
            self._con.execute(
                """INSERT INTO cifras (video_id, titulo, url, dados, criado_em) VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(video_id) DO UPDATE SET titulo=excluded.titulo, url=excluded.url,
                   dados=excluded.dados, criado_em=excluded.criado_em, editado_em=NULL""",
                (cifra.video_id, cifra.titulo, cifra.url, json.dumps(cifra.to_dict(), ensure_ascii=False), time.time()),
            )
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
            self._con.commit()
        return cur.rowcount > 0

    def apagar(self, video_id: str) -> bool:
        with self._trava:
            cur = self._con.execute("DELETE FROM cifras WHERE video_id = ?", (video_id,))
            self._con.commit()
        return cur.rowcount > 0
