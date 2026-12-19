"""[10] A grade de semicolcheias, a partir das batidas e dos tempos fortes, e as notas puxadas para ela."""

from __future__ import annotations

import bisect
from collections import Counter
from dataclasses import dataclass, field
from statistics import median

from ..modelos import SegmentoAcorde
from .notas import Nota

POR_TEMPO = 4  # semicolcheias
MAX_NOTAS = 6  # seis cordas


@dataclass
class Grade:
    tempos: list[float]  # instante de cada semicolcheia
    tempos_por_compasso: int

    def indice_do(self, t: float) -> int:
        i = bisect.bisect_left(self.tempos, t)
        if i == 0:
            return 0
        if i >= len(self.tempos):
            return len(self.tempos) - 1
        return i if self.tempos[i] - t < t - self.tempos[i - 1] else i - 1


@dataclass
class Evento:
    slot: int  # semicolcheia desde o começo da grade (que começa num tempo forte)
    notas: list[int]  # MIDI, do grave ao agudo
    acorde: str


@dataclass
class Base:
    eventos: list[Evento]
    tempos_por_compasso: int
    bpm: float
    total_slots: int
    tempos: list[float] = field(default_factory=list)

    @property
    def slots_por_compasso(self) -> int:
        return self.tempos_por_compasso * POR_TEMPO

    def to_dict(self) -> dict:
        return {
            "eventos": [{"slot": e.slot, "notas": e.notas, "acorde": e.acorde} for e in self.eventos],
            "tempos_por_compasso": self.tempos_por_compasso, "bpm": self.bpm,
            "total_slots": self.total_slots, "tempos": self.tempos,
        }

    @classmethod
    def from_dict(cls, d: dict) -> Base:
        return cls(
            eventos=[Evento(e["slot"], list(e["notas"]), e["acorde"]) for e in d["eventos"]],
            tempos_por_compasso=d["tempos_por_compasso"], bpm=d["bpm"],
            total_slots=d["total_slots"], tempos=d.get("tempos", []),
        )


def _compasso(batidas: list[tuple[float, int]]) -> int:
    # A posição da batida antes de cada tempo forte diz quantos tempos o compasso tem.
    antes_do_um = [batidas[i - 1][1] for i in range(1, len(batidas)) if batidas[i][1] == 1]
    if not antes_do_um:
        return max((p for _, p in batidas), default=4) or 4
    return Counter(antes_do_um).most_common(1)[0][0]


def fazer_grade(batidas: list[tuple[float, int]], inicio_musica: float, fim_musica: float | None = None) -> Grade:
    tpc = _compasso(batidas)
    tempos = [t for t, _ in batidas]
    passo = median(b - a for a, b in zip(tempos, tempos[1:])) if len(tempos) > 1 else 0.5
    primeiro_um = next((i for i, (_, p) in enumerate(batidas) if p == 1), 0)
    tempos = tempos[primeiro_um:]
    # A anacruse (notas antes do primeiro tempo forte) ganha compassos inteiros antes.
    while tempos[0] > inicio_musica:
        tempos = [tempos[0] - passo * (k + 1) for k in reversed(range(tpc))] + tempos
    # E o fim, até completar o compasso e passar do fim da música.
    fim = max(fim_musica or 0.0, tempos[-1])
    while len(tempos) % tpc != 1 or tempos[-1] <= fim:
        tempos.append(tempos[-1] + passo)
    grade = []
    for a, b in zip(tempos, tempos[1:]):
        grade += [a + (b - a) * k / POR_TEMPO for k in range(POR_TEMPO)]
    grade.append(tempos[-1])
    return Grade([round(t, 4) for t in grade], tpc)


def _acorde_em(acordes: list[SegmentoAcorde], t: float) -> str:
    for s in acordes:
        if s.inicio <= t < s.fim:
            return s.rotulo
    return "N"


def quantizar(notas: list[Nota], grade: Grade, acordes: list[SegmentoAcorde]) -> Base:
    por_slot: dict[int, dict[int, float]] = {}
    for n in notas:
        slot = grade.indice_do(n.inicio)
        atual = por_slot.setdefault(slot, {})
        atual[n.midi] = max(atual.get(n.midi, 0.0), n.forca)
    eventos = []
    for slot in sorted(por_slot):
        fortes = sorted(por_slot[slot], key=lambda m: -por_slot[slot][m])[:MAX_NOTAS]
        eventos.append(Evento(slot, sorted(fortes), _acorde_em(acordes, grade.tempos[slot])))
    passo = (grade.tempos[-1] - grade.tempos[0]) / max(1, len(grade.tempos) - 1)
    bpm = round(60.0 / (passo * POR_TEMPO), 1) if passo > 0 else 0.0
    return Base(eventos, grade.tempos_por_compasso, bpm, len(grade.tempos) - 1, grade.tempos)
