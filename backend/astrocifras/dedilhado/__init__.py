"""O dedilhado do violão do vídeo: notas → grade → (na hora do pedido) tab, padrão e partitura."""

from __future__ import annotations

from dataclasses import asdict
from typing import Callable

from .grade import Base, fazer_grade, quantizar
from .notas import Nota


def gerar(url: str, avisar: Callable[[str], None] = lambda _e: None) -> Base:
    from ..etapas.ritmo import tempos_fortes
    from ..pipeline import acordes_da_musica, guardado, preparar
    from .notas import transcrever

    _, pasta, wav, _, _, instrumental = preparar(url, avisar)
    avisar("dedilhado")
    # O instrumental (sem a voz) é o violão num cover de voz e violão: a voz confundiria as notas.
    notas = [Nota(**n) for n in guardado(pasta / "notas.json", lambda: [asdict(n) for n in transcrever(instrumental)])]
    batidas = [tuple(b) for b in guardado(pasta / "tempos_fortes.json", lambda: tempos_fortes(wav))]
    acordes = acordes_da_musica(pasta, instrumental)
    if not notas or not batidas:
        return Base([], 4, 0.0, 0, [])
    grade = fazer_grade(batidas, notas[0].inicio, max(n.fim for n in notas))
    return quantizar(notas, grade, acordes)
