"""[6] Tom da música (madmom)."""

from __future__ import annotations

from pathlib import Path


def rotulo_do_tom(rotulo: str) -> str:
    """'F# minor' → 'F#m', 'Bb major' → 'Bb'."""
    nota, _, modo = rotulo.partition(" ")
    return nota + ("m" if modo == "minor" else "")


def tom(wav: Path) -> str:
    from madmom.features.key import CNNKeyRecognitionProcessor, key_prediction_to_label

    return rotulo_do_tom(key_prediction_to_label(CNNKeyRecognitionProcessor()(str(wav))))
