"""[5] Batidas e andamento (madmom)."""

from __future__ import annotations

from pathlib import Path

import numpy as np


def batidas(wav: Path) -> tuple[list[float], float]:
    from madmom.features.beats import DBNBeatTrackingProcessor, RNNBeatProcessor

    ativacao = RNNBeatProcessor()(str(wav))
    tempos = DBNBeatTrackingProcessor(fps=100)(ativacao)
    lista = [float(t) for t in tempos]
    bpm = float(60.0 / np.median(np.diff(lista))) if len(lista) > 2 else 0.0
    return lista, round(bpm, 1)


def tempos_fortes(wav: Path) -> list[tuple[float, int]]:
    """Cada batida com a posição no compasso (1 = tempo forte), em compasso de 3 ou de 4."""
    from madmom.features.downbeats import DBNDownBeatTrackingProcessor, RNNDownBeatProcessor

    ativacao = RNNDownBeatProcessor()(str(wav))
    linhas = DBNDownBeatTrackingProcessor(beats_per_bar=[3, 4], fps=100)(ativacao)
    return [(float(t), int(p)) for t, p in linhas]
