"""[12] O padrão da mão direita que se repete: P (polegar) no baixo, I na 3ª corda, M na 2ª, A na 1ª.

A transcrição erra uma nota aqui e ali, então compassos "parecidos" (não idênticos) contam como o mesmo padrão.
"""

from __future__ import annotations

from collections import Counter

from .grade import Base
from .tab import Posicao, por_compasso

PARECIDO = 0.6
_DEDO = {6: "P", 5: "P", 4: "P", 3: "I", 2: "M", 1: "A"}


def _desenho(compasso) -> frozenset[tuple[int, str]]:
    itens = set()
    for slot, posicoes, _ in compasso:
        dedos = sorted({_DEDO[c] for c, _ in posicoes}, key="PIMA".index)
        itens.add((slot, "+".join(dedos)))
    return frozenset(itens)


def _jaccard(a: frozenset, b: frozenset) -> float:
    return len(a & b) / len(a | b) if a or b else 1.0


def padroes(base: Base, tab: list[list[Posicao]]) -> list[dict]:
    compassos = por_compasso(base, tab)
    grupos: list[dict] = []  # {"modelo": desenho, "membros": [(numero, desenho)]}
    for numero, c in enumerate(compassos, start=1):
        if not c:
            continue
        d = _desenho(c)
        alvo = max(grupos, key=lambda g: _jaccard(g["modelo"], d), default=None)
        if alvo and _jaccard(alvo["modelo"], d) >= PARECIDO:
            alvo["membros"].append((numero, d))
        else:
            grupos.append({"modelo": d, "membros": [(numero, d)]})

    repetidos = sorted((g for g in grupos if len(g["membros"]) >= 2), key=lambda g: -len(g["membros"]))
    out = []
    for i, g in enumerate(repetidos):
        # O desenho do padrão é o que aparece em pelo menos metade dos compassos do grupo.
        contagem = Counter(item for _, d in g["membros"] for item in d)
        metade = len(g["membros"]) / 2
        passos = sorted((item for item, n in contagem.items() if n >= metade), key=lambda it: it[0])
        out.append({
            "nome": chr(ord("A") + i),
            "texto": "-".join(dedos for _, dedos in passos),
            "passos": [{"slot": s, "dedos": dedos} for s, dedos in passos],
            "compassos": [n for n, _ in g["membros"]],
        })
    return out
