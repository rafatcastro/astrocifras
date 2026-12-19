"""[9] As notas do violão: o basic-pitch transforma o áudio em notas; aqui sai o que não é violão."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

MIDI_MIN, MIDI_MAX = 40, 88  # Mi grave solto até a casa 24 da 1ª corda
FORCA_MIN = 0.35
DURACAO_MIN = 0.05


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
        # A mesma nota logo depois da outra é a corda tocada de novo: o basic-pitch só abre nota com ataque.
        # Juntar as coladas (como antes) jogava fora um terço das notas de um dedilhado.
        if anterior and n.inicio < anterior.fim:
            anterior.fim = n.inicio
        out.append(n)
        ultima[n.midi] = n
    return out


def transcrever(wav: Path) -> list[tuple[float, float, int, float]]:
    """A saída crua do basic-pitch (início, fim, MIDI, força): o cache guarda isto, e a limpeza pode mudar sem
    transcrever de novo."""
    from basic_pitch.inference import predict

    _, _, eventos = predict(str(wav))
    return [(float(i), float(f), int(m), float(c)) for i, f, m, c, *_ in eventos]
