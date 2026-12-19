"""[10] A grade de semicolcheias, a partir das batidas e dos tempos fortes, e as notas puxadas para ela."""

from __future__ import annotations

import bisect
from collections import Counter
from dataclasses import dataclass, field
from statistics import median

from ..modelos import SegmentoAcorde
from .notas import Nota

POR_TEMPO = 4  # semicolcheias (o padrão; o dedilhado gera em fusas, 8, para as notas rápidas)
MAX_NOTAS = 6  # seis cordas
VERSAO = 2  # base guardada com versão menor é refeita (a 1 não tinha duração, força nem arpejo, e o pulso trocava de nível)
ARPEJO = 0.03  # 3+ notas espalhadas por mais que isso no mesmo ponto: arpejo (brush), não acorde plaqueado


@dataclass
class Grade:
    tempos: list[float]  # instante de cada ponto da grade
    tempos_por_compasso: int
    por_tempo: int = POR_TEMPO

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
    fim: int = 0  # semicolcheia em que a nota mais longa para de soar (0 = até o próximo ponto)
    forca: float = 0.5  # a da nota mais forte, de 0 a 1
    arpejo: str = ""  # "d" do grave ao agudo, "u" do agudo ao grave


@dataclass
class Base:
    eventos: list[Evento]
    tempos_por_compasso: int
    bpm: float
    total_slots: int
    tempos: list[float] = field(default_factory=list)
    por_tempo: int = POR_TEMPO

    @property
    def slots_por_compasso(self) -> int:
        return self.tempos_por_compasso * self.por_tempo

    def to_dict(self) -> dict:
        return {
            "versao": VERSAO,
            "eventos": [
                {"slot": e.slot, "notas": e.notas, "acorde": e.acorde, "fim": e.fim, "forca": e.forca, "arpejo": e.arpejo}
                for e in self.eventos
            ],
            "tempos_por_compasso": self.tempos_por_compasso, "bpm": self.bpm,
            "total_slots": self.total_slots, "tempos": self.tempos, "por_tempo": self.por_tempo,
        }

    @classmethod
    def from_dict(cls, d: dict) -> Base:
        return cls(
            eventos=[
                Evento(e["slot"], list(e["notas"]), e["acorde"], e.get("fim", 0), e.get("forca", 0.5), e.get("arpejo", ""))
                for e in d["eventos"]
            ],
            tempos_por_compasso=d["tempos_por_compasso"], bpm=d["bpm"],
            total_slots=d["total_slots"], tempos=d.get("tempos", []), por_tempo=d.get("por_tempo", POR_TEMPO),
        )


def _compasso(batidas: list[tuple[float, int]]) -> int:
    # A posição da batida antes de cada tempo forte diz quantos tempos o compasso tem.
    antes_do_um = [batidas[i - 1][1] for i in range(1, len(batidas)) if batidas[i][1] == 1]
    if not antes_do_um:
        return max((p for _, p in batidas), default=4) or 4
    return Counter(antes_do_um).most_common(1)[0][0]


def fazer_grade(
    batidas: list[tuple[float, int]], inicio_musica: float, fim_musica: float | None = None, por_tempo: int = POR_TEMPO,
) -> Grade:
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
        grade += [a + (b - a) * k / por_tempo for k in range(por_tempo)]
    grade.append(tempos[-1])
    return Grade([round(t, 4) for t in grade], tpc, por_tempo)


def _acorde_em(acordes: list[SegmentoAcorde], t: float) -> str:
    for s in acordes:
        if s.inicio <= t < s.fim:
            return s.rotulo
    return "N"


def _arpejo(notas: list[Nota]) -> str:
    if len(notas) < 3:
        return ""
    por_tempo = sorted(notas, key=lambda n: n.inicio)
    if por_tempo[-1].inicio - por_tempo[0].inicio < ARPEJO:
        return ""
    alturas = [n.midi for n in por_tempo]
    if alturas == sorted(alturas):
        return "d"
    if alturas == sorted(alturas, reverse=True):
        return "u"
    return ""


def _pontos(notas: list[Nota], grade: Grade):
    """(ponto da grade, notas) de cada ataque.

    Numa grade em fusas, cada nota vai para a semicolcheia mais perto: a mão direita quase sempre está nela, e a
    fusa só por imprecisão do tempo poluiria a partitura. A exceção é quando dois ataques distintos (mais que 40%
    de uma semicolcheia entre eles) caem na mesma semicolcheia: são notas rápidas, e cada grupo fica na sua fusa.
    """
    if grade.por_tempo <= POR_TEMPO:
        por: dict[int, list[Nota]] = {}
        for n in notas:
            por.setdefault(grade.indice_do(n.inicio), []).append(n)
        return sorted(por.items())
    passo = grade.por_tempo // POR_TEMPO  # pontos da grade por semicolcheia
    por16: dict[int, list[Nota]] = {}
    for n in notas:
        i = grade.indice_do(n.inicio)
        candidatos = [k for k in (i - i % passo, i - i % passo + passo) if k < len(grade.tempos)]
        s = min(candidatos, key=lambda k: abs(grade.tempos[k] - n.inicio))
        por16.setdefault(s, []).append(n)
    out: dict[int, list[Nota]] = {}
    for s, grupo in por16.items():
        grupo.sort(key=lambda n: n.inicio)
        semi = grade.tempos[min(s + passo, len(grade.tempos) - 1)] - grade.tempos[s] or 0.25
        lacunas = [(b.inicio - a.inicio, k + 1) for k, (a, b) in enumerate(zip(grupo, grupo[1:]))]
        maior = max(lacunas, default=(0.0, 0))
        if maior[0] < 0.4 * semi:
            out.setdefault(s, []).extend(grupo)
            continue
        cedo, tarde = grupo[: maior[1]], grupo[maior[1]:]
        p_cedo = grade.indice_do(sum(n.inicio for n in cedo) / len(cedo))
        p_tarde = max(p_cedo + 1, grade.indice_do(sum(n.inicio for n in tarde) / len(tarde)))
        out.setdefault(p_cedo, []).extend(cedo)
        out.setdefault(min(p_tarde, len(grade.tempos) - 1), []).extend(tarde)
    return sorted(out.items())


def quantizar(notas: list[Nota], grade: Grade, acordes: list[SegmentoAcorde]) -> Base:
    por_slot: dict[int, dict[int, Nota]] = {}
    for slot, grupo in _pontos(notas, grade):
        atual = por_slot.setdefault(slot, {})
        for n in grupo:
            if n.midi not in atual or n.forca > atual[n.midi].forca:
                atual[n.midi] = n
    eventos = []
    for slot in sorted(por_slot):
        fortes = sorted(por_slot[slot].values(), key=lambda n: -n.forca)[:MAX_NOTAS]
        fim = max(slot + 1, max(grade.indice_do(n.fim) for n in fortes))
        eventos.append(Evento(
            slot, sorted(n.midi for n in fortes), _acorde_em(acordes, grade.tempos[slot]),
            fim, round(max(n.forca for n in fortes), 3), _arpejo(fortes),
        ))
    passo = (grade.tempos[-1] - grade.tempos[0]) / max(1, len(grade.tempos) - 1)
    bpm = round(60.0 / (passo * grade.por_tempo), 1) if passo > 0 else 0.0
    return Base(eventos, grade.tempos_por_compasso, bpm, len(grade.tempos) - 1, grade.tempos, grade.por_tempo)
