"""O dedilhado do violão do vídeo: notas → grade → (na hora do pedido) tab, padrão e partitura."""

from __future__ import annotations

from typing import Callable

from .grade import Base, fazer_grade, quantizar


def gerar(url: str, avisar: Callable[[str], None] = lambda _e: None) -> Base:
    from ..etapas.ritmo import batidas as batidas_da_cifra, tempos_fortes
    from ..pipeline import acordes_da_musica, guardado, preparar
    from .notas import limpar, transcrever
    from .pulso import pulso

    _, pasta, wav, _, _, instrumental = preparar(url, avisar)
    avisar("dedilhado")
    # O instrumental (sem a voz) é o violão num cover de voz e violão: a voz confundiria as notas.
    brutas = guardado(pasta / "notas-brutas.json", lambda: transcrever(instrumental))
    notas = limpar([tuple(n) for n in brutas])
    rastreador = [tuple(b) for b in guardado(pasta / "tempos_fortes.json", lambda: tempos_fortes(wav))]
    ritmo = guardado(pasta / "ritmo.json", lambda: dict(zip(("batidas", "bpm"), batidas_da_cifra(wav))))
    acordes = acordes_da_musica(pasta, instrumental)
    batidas = pulso(rastreador, ritmo["batidas"], [s.inicio for s in acordes], [n.inicio for n in notas])
    if not notas or not batidas:
        return Base([], 4, 0.0, 0, [])
    # Grade em fusas: as notas ficam na semicolcheia, menos as rápidas que dividem uma (ver grade._pontos).
    grade = fazer_grade(batidas, notas[0].inicio, max(n.fim for n in notas), por_tempo=8)
    return quantizar(notas, grade, acordes)
