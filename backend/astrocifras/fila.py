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
# Devolve a base do dedilhado (astrocifras.dedilhado.grade.Base): tem to_dict().
Dedilhar = Callable[[str, Callable[[str], None]], object]


@dataclass
class Job:
    job_id: str
    video_id: str
    url: str
    etapa: str = "na fila"
    mensagem: str = ""
    tipo: str = "cifra"  # "cifra" (cifra e depois dedilhado) ou "dedilhado" (só ele, para música antiga)

    def to_dict(self) -> dict:
        return asdict(self)


class Fila:
    def __init__(self, banco: Banco, rodar: Rodar, dedilhar: Dedilhar | None = None):
        self._banco = banco
        self._rodar = rodar
        self._dedilhar = dedilhar
        self._jobs: dict[str, Job] = {}
        self._pendentes: queue.Queue[Job] = queue.Queue()
        self._trava = threading.Lock()
        threading.Thread(target=self._trabalhar, daemon=True).start()

    @property
    def faz_dedilhado(self) -> bool:
        return self._dedilhar is not None

    def ativo_do(self, video_id: str) -> Job | None:
        return next((j for j in self.ativos() if j.video_id == video_id), None)

    def enfileirar(self, url: str, video_id: str, tipo: str = "cifra") -> Job:
        with self._trava:
            # Colar de novo o vídeo que já está andando não começa outro processamento.
            for j in self._jobs.values():
                if j.video_id == video_id and j.etapa not in ("pronto", "erro"):
                    return j
            job = Job(job_id=uuid.uuid4().hex[:12], video_id=video_id, url=url, tipo=tipo)
            self._jobs[job.job_id] = job
        self._pendentes.put(job)
        return job

    def obter(self, job_id: str) -> Job | None:
        return self._jobs.get(job_id)

    def ativos(self) -> list[Job]:
        with self._trava:  # enfileirar insere de outra thread: iterar sem a trava podia estourar
            return [j for j in self._jobs.values() if j.etapa not in ("pronto", "erro")]

    def _fazer_dedilhado(self, job: Job, avisar: Callable[[str], None]) -> bool:
        def avisar_dedilhado(etapa: str) -> None:
            # Música antiga pode ter de baixar e separar de novo; depois disso a etapa é sempre "dedilhado".
            avisar(etapa if job.tipo == "dedilhado" else "dedilhado")

        try:
            base = self._dedilhar(job.url, avisar_dedilhado)
            self._banco.salvar_dedilhado(job.video_id, base.to_dict())
            return True
        except Exception as e:  # o dedilhado falhar não pode estragar a cifra que já saiu
            traceback.print_exc()
            job.mensagem = mensagem_de_erro(e)
            self._banco.erro_dedilhado(job.video_id, job.mensagem)
            return False

    def _trabalhar(self) -> None:
        while True:
            job = self._pendentes.get()
            try:
                def avisar(etapa: str, job=job) -> None:
                    job.etapa = etapa

                if job.tipo == "cifra":
                    cifra = self._rodar(job.url, avisar)
                    # A cifra é salva antes do dedilhado: a tela já abre enquanto ele é gerado.
                    self._banco.salvar(cifra)
                if self._dedilhar:
                    job.etapa = "dedilhado"
                    if not self._fazer_dedilhado(job, avisar) and job.tipo == "dedilhado":
                        job.etapa = "erro"
                        continue
                job.etapa = "pronto"
            except Exception as e:  # o servidor não pode cair por causa de uma música
                traceback.print_exc()
                job.mensagem = mensagem_de_erro(e)
                job.etapa = "erro"
