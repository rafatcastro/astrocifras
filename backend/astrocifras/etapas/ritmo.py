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
