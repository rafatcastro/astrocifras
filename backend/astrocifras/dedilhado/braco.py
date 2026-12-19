"""O braço do violão: onde cada nota mora e os moldes de acorde que a mão esquerda segura.

Os moldes são os mesmos dos diagramas da tela (web/src/diagrama.ts): a tab sai com a digitação que a pessoa vê.
"""

from __future__ import annotations

import re

from ..teoria import _INDICE

AFINACAO = {6: 40, 5: 45, 4: 50, 3: 55, 2: 59, 1: 64}  # E2 A2 D3 G3 B3 E4
CASA_MAX = 15
X = -1

_ABERTOS = {
    "C": [X, 3, 2, 0, 1, 0], "C7": [X, 3, 2, 3, 1, 0], "C7M": [X, 3, 2, 0, 0, 0], "C6": [X, 3, 2, 2, 1, 0],
    "D": [X, X, 0, 2, 3, 2], "Dm": [X, X, 0, 2, 3, 1], "D7": [X, X, 0, 2, 1, 2], "Dm7": [X, X, 0, 2, 1, 1],
    "D7M": [X, X, 0, 2, 2, 2], "Dsus4": [X, X, 0, 2, 3, 3], "Dsus2": [X, X, 0, 2, 3, 0], "D6": [X, X, 0, 2, 0, 2],
    "G": [3, 2, 0, 0, 0, 3], "G7": [3, 2, 0, 0, 0, 1], "G7M": [3, 2, 0, 0, 0, 2], "G6": [3, 2, 0, 0, 0, 0],
    "B7": [X, 2, 1, 2, 0, 2],
}
_MI = {
    "": [0, 2, 2, 1, 0, 0], "m": [0, 2, 2, 0, 0, 0], "7": [0, 2, 0, 1, 0, 0], "m7": [0, 2, 0, 0, 0, 0],
    "7M": [0, 2, 1, 1, 0, 0], "sus4": [0, 2, 2, 2, 0, 0], "m(7M)": [0, 2, 1, 0, 0, 0],
}
_LA = {
    "": [X, 0, 2, 2, 2, 0], "m": [X, 0, 2, 2, 1, 0], "7": [X, 0, 2, 0, 2, 0], "m7": [X, 0, 2, 0, 1, 0],
    "7M": [X, 0, 2, 1, 2, 0], "sus4": [X, 0, 2, 2, 3, 0], "sus2": [X, 0, 2, 2, 0, 0], "6": [X, 0, 2, 2, 2, 2],
    "m6": [X, 0, 2, 2, 1, 2], "m(7M)": [X, 0, 2, 1, 1, 0], "+": [X, 0, 3, 2, 2, 1], "°": [X, 0, 1, 2, 1, X],
    "°7": [X, 0, 1, 2, 1, 2], "m7(b5)": [X, 0, 1, 0, 1, X],
}
_SIMPLIFICAR = {"9": "7", "7M(9)": "7M", "m7(9)": "m7", "add9": "", "7(9)": "7"}
_SUSTENIDOS = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
_ACORDE = re.compile(r"^([A-G][#b]?)([^/]*)(?:/[A-G][#b]?)?$")


def posicoes(midi: int, capo: int = 0) -> list[tuple[int, int]]:
    """(corda, casa) onde a nota soa; a casa conta a partir do capotraste."""
    out = []
    for corda, solta in AFINACAO.items():
        casa = midi - solta - capo
        if 0 <= casa <= CASA_MAX:
            out.append((corda, casa))
    return out


def alcance(capo: int) -> tuple[int, int]:
    return AFINACAO[6] + capo, AFINACAO[1] + capo + CASA_MAX


def molde(acorde: str) -> dict[int, int]:
    """Casa de cada corda no desenho do acorde (sem as que não tocam). Vazio se não houver desenho."""
    m = _ACORDE.match(acorde or "")
    if not m or m.group(1) not in _INDICE:
        return {}
    raiz, sufixo = m.groups()
    nota = _INDICE[raiz]
    qual = sufixo if (sufixo in _MI or sufixo in _LA) else _SIMPLIFICAR.get(
        sufixo, "m" if sufixo.startswith("m") and not sufixo.startswith("maj") else "")
    natural = _SUSTENIDOS[nota]
    casas = _ABERTOS.get(natural + qual) or _ABERTOS.get(natural + sufixo)
    if not casas:
        opcoes = []
        if qual in _MI:
            opcoes.append(((nota - 4) % 12, _MI[qual]))
        if qual in _LA:
            opcoes.append(((nota - 9) % 12, _LA[qual]))
        if not opcoes:
            return {}
        pestana, forma = min(opcoes)
        casas = [c if c < 0 else c + pestana for c in forma]
    return {6 - i: c for i, c in enumerate(casas) if c >= 0}
