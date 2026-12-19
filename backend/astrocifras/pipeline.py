"""Roda as etapas em ordem. Cada uma grava o resultado na pasta do vídeo: se o app fechar no meio,
a próxima vez continua de onde parou, e ajustar o alinhador não obriga a separar a voz de novo."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Callable

from .alinhar import limpar, montar_linhas, quantizar
from .config import pasta_job
from .etapas.baixar import baixar, id_do_video
from .modelos import Cifra, Palavra, SegmentoAcorde
from .teoria import transpor, usa_bemois

ETAPAS = ["baixando", "separando", "acordes", "letra", "alinhando"]


def guardado(arquivo: Path, calcular: Callable[[], object]):
    if arquivo.exists():
        return json.loads(arquivo.read_text())
    valor = calcular()
    arquivo.write_text(json.dumps(valor, ensure_ascii=False))
    return valor


def preparar(url: str, avisar: Callable[[str], None]):
    """Baixa e separa (ou acha no cache): (video_id, pasta, wav, título, voz, instrumental)."""
    video_id = id_do_video(url)
    if not video_id:
        raise ValueError("Esse link não parece ser de um vídeo do YouTube.")
    pasta = pasta_job(video_id)

    avisar("baixando")
    wav, titulo = baixar(url, pasta)

    avisar("separando")
    from .etapas.separar import separar

    voz, instrumental = separar(wav, pasta)
    return video_id, pasta, wav, titulo, voz, instrumental


def acordes_da_musica(pasta: Path, instrumental: Path) -> list[SegmentoAcorde]:
    from .etapas.acordes import acordes

    return [SegmentoAcorde(**s) for s in guardado(pasta / "acordes.json",
                                                   lambda: [asdict(s) for s in acordes(instrumental)])]


def rodar(url: str, avisar: Callable[[str], None] = lambda _e: None) -> Cifra:
    video_id, pasta, wav, titulo, voz, instrumental = preparar(url, avisar)

    avisar("acordes")
    from .etapas.ritmo import batidas
    from .etapas.tom import tom

    segs = acordes_da_musica(pasta, instrumental)
    ritmo = guardado(pasta / "ritmo.json", lambda: dict(zip(("batidas", "bpm"), batidas(wav))))
    tonalidade = guardado(pasta / "tom.json", lambda: tom(instrumental))

    avisar("letra")
    from .etapas.letra import letra

    palavras = [Palavra(**p) for p in guardado(pasta / "letra.json", lambda: [asdict(p) for p in letra(voz)])]

    avisar("alinhando")
    bemois = usa_bemois(tonalidade)
    segs = [SegmentoAcorde(s.inicio, s.fim, transpor(s.rotulo, 0, bemois)) for s in segs]
    segs = quantizar(limpar(segs), ritmo["batidas"])
    linhas = montar_linhas(palavras, segs)
    return Cifra(video_id=video_id, titulo=titulo, tom=tonalidade, bpm=ritmo["bpm"], linhas=linhas, url=url)
