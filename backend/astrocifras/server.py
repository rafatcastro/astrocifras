"""API local. Só escuta em 127.0.0.1 e imprime ASTROCIFRAS_URL=, a linha que o app do Mac espera."""

from __future__ import annotations

import os
import socket
import sys
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .banco import Banco
from .config import pasta_dados, pasta_job
from .etapas.baixar import id_do_video
from .fila import Dedilhar, Fila, Rodar
from .modelos import Cifra

_HOSTS = {"127.0.0.1", "localhost"}
# O áudio que a aba Dedilhado toca junto com a partitura: o violão (sem a voz) e o vídeo inteiro.
_FAIXAS = {"violao": "htdemucs/audio/no_vocals.wav", "original": "audio.wav"}


class PedidoJob(BaseModel):
    url: str


class PedidoExportar(BaseModel):
    formato: str
    capo: int = 0


def _salvar_e_mostrar(nome: str, dados: bytes) -> None:
    """Grava em ~/Downloads (sem sobrescrever) e mostra no Finder: a janela do app não baixa arquivos."""
    import subprocess

    pasta = Path.home() / "Downloads"
    pasta.mkdir(exist_ok=True)
    caminho = pasta / nome
    base, ext = caminho.stem, caminho.suffix
    n = 2
    while caminho.exists():
        caminho = pasta / f"{base} ({n}){ext}"
        n += 1
    caminho.write_bytes(dados)
    subprocess.run(["open", "-R", str(caminho)], check=False)


def _pasta_web() -> Path | None:
    caminho = os.environ.get("ASTROCIFRAS_WEB")
    pasta = Path(caminho) if caminho else Path(__file__).resolve().parents[2] / "web" / "dist"
    return pasta if (pasta / "index.html").exists() else None


def _abrir_no_navegador(url: str) -> None:
    import subprocess

    subprocess.run(["open", url], check=False)


def criar_app(banco: Banco, rodar: Rodar, dedilhar: Dedilhar | None = None) -> FastAPI:
    app = FastAPI(title="Astrocifras")
    fila = Fila(banco, rodar, dedilhar)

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

    def _montar_dedilhado(video_id: str, capo: int):
        from .dedilhado.grade import Base
        from .dedilhado.tab import tablatura

        cifra = banco.obter(video_id)
        guardado = banco.obter_dedilhado(video_id)
        if not cifra or not guardado or guardado[0] != "pronto":
            raise HTTPException(404, "Dedilhado não encontrado.")
        if not 0 <= capo <= 12:
            raise HTTPException(400, "Capotraste entre 0 e 12.")
        base = Base.from_dict(guardado[1])
        return cifra, base, tablatura(base, capo)

    @app.get("/api/dedilhado/{video_id}")
    def dedilhado(video_id: str, capo: int = 0):
        from .dedilhado.grade import VERSAO
        from .dedilhado.padrao import padroes
        from .dedilhado.partitura import alphatex, andamento, sincronia
        from .dedilhado.tab import por_compasso

        if fila.faz_dedilhado and fila.ativo_do(video_id):
            return {"estado": "gerando"}
        guardado = banco.obter_dedilhado(video_id)
        if not guardado:
            return {"estado": "ausente"}
        if guardado[0] == "erro":
            return {"estado": "erro", "mensagem": guardado[2] or ""}
        if fila.faz_dedilhado and (guardado[1] or {}).get("versao", 1) < VERSAO and banco.obter(video_id):
            # Tirado por uma versão que perdia notas e trocava o andamento: refaz sozinho (o cache do áudio fica).
            fila.enfileirar(f"https://www.youtube.com/watch?v={video_id}", video_id, "dedilhado")
            return {"estado": "gerando"}
        cifra, base, tab = _montar_dedilhado(video_id, capo)
        return {
            "estado": "pronto",
            "vazio": not base.eventos,
            "padroes": padroes(base, tab),
            "compassos": len(por_compasso(base, tab)),
            "bpm": base.bpm,
            "andamento": andamento(base, tab),
            "tempos_por_compasso": base.tempos_por_compasso,
            "alphatex": alphatex(base, tab, cifra.titulo, capo),
            "sincronia": sincronia(base, tab),
            "audio": {f: (pasta_job(video_id) / c).exists() for f, c in _FAIXAS.items()},
        }

    @app.get("/api/dedilhado/{video_id}/audio")
    def audio(video_id: str, faixa: str = "violao"):
        # Só os dois arquivos do cache da música: o id passa pela mesma validação de sempre e a faixa é um nome fixo.
        if faixa not in _FAIXAS or not banco.obter(video_id):
            raise HTTPException(404, "Áudio não encontrado.")
        arquivo = pasta_job(video_id) / _FAIXAS[faixa]
        if not arquivo.exists():
            raise HTTPException(404, "Áudio não encontrado.")
        return FileResponse(arquivo, media_type="audio/wav")

    @app.post("/api/dedilhado/{video_id}")
    def pedir_dedilhado(video_id: str):
        cifra = banco.obter(video_id)
        if not cifra:
            raise HTTPException(404, "Cifra não encontrada.")
        if not fila.faz_dedilhado:
            raise HTTPException(400, "Este servidor não tira dedilhado.")
        return fila.enfileirar(f"https://www.youtube.com/watch?v={video_id}", video_id, "dedilhado").to_dict()

    @app.post("/api/dedilhado/{video_id}/exportar")
    def exportar(video_id: str, pedido: PedidoExportar):
        from .dedilhado.partitura import midi, musicxml

        if pedido.formato not in ("musicxml", "mid"):
            raise HTTPException(400, "Formato: musicxml ou mid.")
        cifra, base, tab = _montar_dedilhado(video_id, pedido.capo)
        dados = musicxml(base, tab, cifra.titulo, pedido.capo) if pedido.formato == "musicxml" else midi(base)
        nome = "".join(ch for ch in cifra.titulo if ch not in '/:\\') or video_id
        _salvar_e_mostrar(f"{nome} - dedilhado.{pedido.formato}", dados)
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
    import time

    # A tela guarda suas escolhas (última música, capo, aba) por endereço: mudar de porta as perde.
    # Ao reabrir o app, o servidor anterior pode ainda estar soltando a porta; espera um pouco por ela.
    for tentativa in range(30):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", preferida))
                return preferida
            except OSError:
                time.sleep(0.2)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main() -> None:
    import uvicorn

    from .dedilhado import gerar
    from .pipeline import rodar

    # Aberto pelo Dock, o app não herda o PATH do terminal: o ffmpeg e o deno (que resolve o desafio
    # do YouTube) moram no Homebrew.
    os.environ["PATH"] = os.pathsep.join(["/opt/homebrew/bin", "/usr/local/bin", os.environ.get("PATH", "")])
    porta = _porta_livre(int(os.environ.get("PORT", "7788")))
    app = criar_app(Banco(pasta_dados() / "app.db"), rodar, gerar)
    print(f"ASTROCIFRAS_URL=http://127.0.0.1:{porta}", flush=True)
    sys.stdout.flush()
    uvicorn.run(app, host="127.0.0.1", port=porta, log_level="warning")
