"""[3] Acordes com tempo (madmom, CNN + CRF; só maiores e menores)."""

from __future__ import annotations

from pathlib import Path

from ..modelos import SegmentoAcorde
from ..teoria import normalizar


def acordes(wav: Path) -> list[SegmentoAcorde]:
    from madmom.features.chords import CNNChordFeatureProcessor, CRFChordRecognitionProcessor

    caracteristicas = CNNChordFeatureProcessor()(str(wav))
    rotulos = CRFChordRecognitionProcessor()(caracteristicas)
    return [SegmentoAcorde(float(i), float(f), normalizar(str(r))) for i, f, r in rotulos]
