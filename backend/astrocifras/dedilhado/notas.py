"""[9] As notas do violão: o basic-pitch transforma o áudio em notas; aqui sai o que não é violão."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

MIDI_MIN, MIDI_MAX = 40, 88  # Mi grave solto até a casa 24 da 1ª corda
FORCA_MIN = 0.35
DURACAO_MIN = 0.05
COLADA = 0.04  # a mesma nota de novo em menos que isso é o basic-pitch partindo uma nota longa


@dataclass
class Nota:
    inicio: float
    fim: float
    midi: int
    forca: float


def limpar(notas: list[tuple]) -> list[Nota]:
    boas = sorted(
        (Nota(float(i), float(f), int(m), float(c)) for i, f, m, c, *_ in notas
         if MIDI_MIN <= m <= MIDI_MAX and c >= FORCA_MIN and f - i >= DURACAO_MIN),
        key=lambda n: (n.inicio, n.midi),
    )
    out: list[Nota] = []
    ultima: dict[int, Nota] = {}
    for n in boas:
        anterior = ultima.get(n.midi)
        if anterior and n.inicio - anterior.fim <= COLADA:
            anterior.fim = max(anterior.fim, n.fim)
            continue
        out.append(n)
        ultima[n.midi] = n
    return out


def transcrever(wav: Path) -> list[Nota]:
    from basic_pitch.inference import predict

    _, _, eventos = predict(str(wav))
    return limpar(eventos)
