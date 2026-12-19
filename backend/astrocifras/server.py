"""API local. Só escuta em 127.0.0.1 e imprime ASTROCIFRAS_URL=, a linha que o app do Mac espera."""

from __future__ import annotations

import os
import socket
import sys
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .banco import Banco
from .config import pasta_dados
from .etapas.baixar import id_do_video
from .fila import Fila, Rodar
from .modelos import Cifra

_HOSTS = {"127.0.0.1", "localhost"}


class PedidoJob(BaseModel):
    url: str


def _pasta_web() -> Path | None:
    caminho = os.environ.get("ASTROCIFRAS_WEB")
    pasta = Path(caminho) if caminho else Path(__file__).resolve().parents[2] / "web" / "dist"
    return pasta if (pasta / "index.html").exists() else None


def _abrir_no_navegador(url: str) -> None:
    import subprocess

    subprocess.run(["open", url], check=False)


def criar_app(banco: Banco, rodar: Rodar) -> FastAPI:
    app = FastAPI(title="Astrocifras")
    fila = Fila(banco, rodar)

    @app.middleware("http")
    async def guarda(request: Request, call_next):
        # Contra DNS rebinding: uma página da internet aberta no navegador não fala com este servidor.
        host = (request.headers.get("host") or "").rsplit(":", 1)[0]
        if host not in _HOSTS:
            return JSONResponse({"erro": "host recusado"}, status_code=403)
        return await call_next(request)

    @app.get("/api/saude")
    def saude():
        return {"ok": True}

    @app.post("/api/jobs")
    def criar_job(pedido: PedidoJob):
        video_id = id_do_video(pedido.url)
        if not video_id:
            raise HTTPException(400, "Esse link não parece ser de um vídeo do YouTube.")
        if banco.obter(video_id):
            return {"job_id": None, "video_id": video_id, "etapa": "pronto", "mensagem": ""}
        # O link é montado de novo pelo id: um link de outro site com "youtube.com/watch?v=" no meio
        # passaria na validação e o yt-dlp baixaria do outro site.
        return fila.enfileirar(f"https://www.youtube.com/watch?v={video_id}", video_id).to_dict()

    @app.get("/api/jobs")
    def jobs_ativos():
        return [j.to_dict() for j in fila.ativos()]

    @app.get("/api/jobs/{job_id}")
    def obter_job(job_id: str):
        job = fila.obter(job_id)
        if not job:
            raise HTTPException(404, "Job não encontrado.")
        return job.to_dict()

    @app.post("/api/abrir")
    def abrir(pedido: PedidoJob):
        # A janela do app não abre link em outra aba; quem abre é o navegador do sistema.
        # Só vídeo do YouTube, montado de novo a partir do id: nada do pedido chega cru ao "open".
        video_id = id_do_video(pedido.url)
        if not video_id:
            raise HTTPException(400, "Só links do YouTube.")
        _abrir_no_navegador(f"https://www.youtube.com/watch?v={video_id}")
        return {"ok": True}

    @app.get("/api/cifras")
    def listar():
        return banco.listar()

    @app.get("/api/cifras/{video_id}")
    def obter(video_id: str):
        cifra = banco.obter(video_id)
        if not cifra:
            raise HTTPException(404, "Cifra não encontrada.")
        return cifra.to_dict()

    @app.put("/api/cifras/{video_id}")
    def editar(video_id: str, dados: dict):
        dados["video_id"] = video_id
        try:
            cifra = Cifra.from_dict(dados)
        except (KeyError, TypeError, ValueError) as e:
            raise HTTPException(400, f"Cifra inválida: {e}")
        if not banco.editar(cifra):
            raise HTTPException(404, "Cifra não encontrada.")
        return {"ok": True}

    @app.delete("/api/cifras/{video_id}")
    def apagar(video_id: str):
        if not banco.apagar(video_id):
            raise HTTPException(404, "Cifra não encontrada.")
        return {"ok": True}

    web = _pasta_web()
    if web:
        app.mount("/", StaticFiles(directory=web, html=True), name="web")
    return app


def _porta_livre(preferida: int = 7788) -> int:
    for porta in (preferida, 0):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", porta))
                return s.getsockname()[1]
            except OSError:
                continue
    raise RuntimeError("sem porta livre")


def main() -> None:
    import uvicorn

    from .pipeline import rodar

    # Aberto pelo Dock, o app não herda o PATH do terminal: o ffmpeg e o deno (que resolve o desafio
    # do YouTube) moram no Homebrew.
    os.environ["PATH"] = os.pathsep.join(["/opt/homebrew/bin", "/usr/local/bin", os.environ.get("PATH", "")])
    porta = _porta_livre(int(os.environ.get("PORT", "7788")))
    app = criar_app(Banco(pasta_dados() / "app.db"), rodar)
    print(f"ASTROCIFRAS_URL=http://127.0.0.1:{porta}", flush=True)
    sys.stdout.flush()
    uvicorn.run(app, host="127.0.0.1", port=porta, log_level="warning")
