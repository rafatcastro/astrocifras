"""Nomes de acordes, transposição e capotraste.

A interface (web/src/teoria.ts) espelha transpor e sugerir_capo: a cifra é guardada no tom original e a
troca de tom acontece na tela, sem ir ao servidor.
"""

import re
from collections import Counter

SUSTENIDOS = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
BEMOIS = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]
_INDICE = {n: i for i, n in enumerate(SUSTENIDOS)} | {n: i for i, n in enumerate(BEMOIS)}

# Qualidades do madmom/Chordino (notação Harte) no jeito que o Cifra Club escreve.
_QUALIDADES = {
    "maj": "", "min": "m", "7": "7", "maj7": "7M", "min7": "m7", "dim": "°", "dim7": "°7",
    "aug": "+", "sus4": "sus4", "sus2": "sus2", "hdim7": "m7(b5)", "maj6": "6", "min6": "m6",
    "9": "9", "maj9": "7M(9)", "min9": "m7(9)", "minmaj7": "m(7M)",
}

_ACORDE = re.compile(r"^([A-G][#b]?)([^/]*)(?:/([A-G][#b]?))?$")

# Tons escritos com bemol: o capo e a troca de tom seguem a grafia que um músico espera ler.
_TONS_BEMOL = {"F", "Bb", "Eb", "Ab", "Db", "Gb", "Dm", "Gm", "Cm", "Fm", "Bbm", "Ebm"}

# Acordes sem pestana: o que o capotraste tenta alcançar.
FACEIS = {
    "C", "D", "E", "G", "A", "Am", "Em", "Dm", "C7", "D7", "E7", "G7", "A7", "B7",
    "Am7", "Em7", "Dm7", "Dsus4", "Asus4", "Esus4", "Dsus2", "Asus2", "C7M", "G6",
}


def normalizar(rotulo: str) -> str:
    """'A:min' → 'Am'. A inversão ('/5') sai: o reconhecimento erra muito o baixo."""
    if not rotulo or rotulo in ("N", "X"):
        return "N"
    raiz, _, resto = rotulo.partition(":")
    if raiz not in _INDICE:
        return "N"
    qualidade = resto.split("/")[0].split("(")[0] or "maj"
    return raiz + _QUALIDADES.get(qualidade, "")


def _mover(nota: str, semitons: int, bemois: bool) -> str:
    nomes = BEMOIS if bemois else SUSTENIDOS
    return nomes[(_INDICE[nota] + semitons) % 12]


def transpor(acorde: str, semitons: int, bemois: bool = False) -> str:
    m = _ACORDE.match(acorde)
    if not m:
        return acorde
    raiz, sufixo, baixo = m.groups()
    novo = _mover(raiz, semitons, bemois) + sufixo
    if baixo:
        novo += "/" + _mover(baixo, semitons, bemois)
    return novo


def usa_bemois(tom: str) -> bool:
    return tom in _TONS_BEMOL


def sugerir_capo(acordes: list[str]) -> tuple[int, int]:
    """(casa do capo, semitons para a forma). Só sugere capo quando a música tem pestana.

    Pesa pela frequência: um acorde que aparece a música inteira importa mais que um de passagem.
    Empate fica com a casa mais baixa.
    """
    contagem = Counter(a for a in acordes if a != "N")
    if not contagem:
        return (0, 0)

    def pontos(capo: int) -> int:
        return sum(n for a, n in contagem.items() if transpor(a, -capo) in FACEIS)

    total = sum(contagem.values())
    if pontos(0) == total:
        return (0, 0)
    melhor = max(range(8), key=lambda c: (pontos(c), -c))
    return (melhor, -melhor)
