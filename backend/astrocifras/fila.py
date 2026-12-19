"""Uma música por vez: o Demucs e o Whisper juntos já ocupam a GPU e a memória do Mac inteiras."""

from __future__ import annotations

import queue
import re
import threading
import traceback
import uuid
from dataclasses import asdict, dataclass
from typing import Callable

from .banco import Banco
from .modelos import Cifra

# Os erros mais comuns do yt-dlp, em inglês, no jeito que a pessoa entende.
_ERROS = [
    ("Private video", "Esse vídeo é privado."),
    ("confirm your age", "O YouTube pede login para esse vídeo (restrição de idade)."),
    ("Video unavailable", "Esse vídeo não está disponível."),
    ("members-only", "Esse vídeo é só para membros do canal."),
    ("is not available in your country", "Esse vídeo não está disponível no Brasil."),
    ("Failed to resolve", "Sem conexão com a internet."),
    ("nodename nor servname", "Sem conexão com a internet."),
    ("timed out", "A conexão com o YouTube demorou demais. Tente de novo."),
]


def mensagem_de_erro(e: Exception) -> str:
    texto = str(e)
    for trecho, traducao in _ERROS:
        if trecho in texto:
            return traducao
    texto = re.sub(r"\x1b\[[0-9;]*m", "", texto).removeprefix("ERROR:").strip()
    return texto or e.__class__.__name__


Rodar = Callable[[str, Callable[[str], None]], Cifra]


@dataclass
class Job:
    job_id: str
    video_id: str
    url: str
    etapa: str = "na fila"
    mensagem: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


class Fila:
    def __init__(self, banco: Banco, rodar: Rodar):
        self._banco = banco
        self._rodar = rodar
        self._jobs: dict[str, Job] = {}
        self._pendentes: queue.Queue[Job] = queue.Queue()
        self._trava = threading.Lock()
        threading.Thread(target=self._trabalhar, daemon=True).start()

    def enfileirar(self, url: str, video_id: str) -> Job:
        with self._trava:
            # Colar de novo o vídeo que já está andando não começa outro processamento.
            for j in self._jobs.values():
                if j.video_id == video_id and j.etapa not in ("pronto", "erro"):
                    return j
            job = Job(job_id=uuid.uuid4().hex[:12], video_id=video_id, url=url)
            self._jobs[job.job_id] = job
        self._pendentes.put(job)
        return job

    def obter(self, job_id: str) -> Job | None:
        return self._jobs.get(job_id)

    def ativos(self) -> list[Job]:
        return [j for j in self._jobs.values() if j.etapa not in ("pronto", "erro")]

    def _trabalhar(self) -> None:
        while True:
            job = self._pendentes.get()
            try:
                def avisar(etapa: str, job=job) -> None:
                    job.etapa = etapa

                cifra = self._rodar(job.url, avisar)
                self._banco.salvar(cifra)
                job.etapa = "pronto"
            except Exception as e:  # o servidor não pode cair por causa de uma música
                traceback.print_exc()
                job.mensagem = mensagem_de_erro(e)
                job.etapa = "erro"
