"""[12] O padrão da mão direita que se repete: P (polegar) no baixo, I na 3ª corda, M na 2ª, A na 1ª.

A transcrição erra uma nota aqui e ali, então compassos "parecidos" (não idênticos) contam como o mesmo padrão.
"""

from __future__ import annotations

from .grade import Base
from .tab import Posicao, por_compasso

PARECIDO = 0.55
_DEDO = {6: "P", 5: "P", 4: "P", 3: "I", 2: "M", 1: "A"}


def _desenho(compasso, por_tempo: int = 4) -> frozenset[tuple[int, str]]:
    """O desenho em semicolcheias: a fusa de uma nota rápida não muda o padrão da mão direita."""
    por_semi: dict[int, set[str]] = {}
    for slot, posicoes, _ in compasso:
        por_semi.setdefault(slot * 4 // por_tempo, set()).update(_DEDO[c] for c, _ in posicoes)
    return frozenset((s, "+".join(sorted(d, key="PIMA".index))) for s, d in por_semi.items())


def _parecido(a: frozenset, b: frozenset) -> float:
    """Dice com tolerância: a mesma batida da mão direita uma semicolcheia antes ou depois ainda conta.

    A transcrição desloca nota e inventa nota; comparação exata separava compassos que são o mesmo padrão.
    """
    if not a and not b:
        return 1.0
    sobra = list(b)
    iguais = 0.0
    for slot, dedos in sorted(a):
        par = next((x for x in sobra if x[1] == dedos and abs(x[0] - slot) <= 1), None)
        if par:
            sobra.remove(par)
            iguais += 1.0 if par[0] == slot else 0.75
    return 2 * iguais / (len(a) + len(b))


def padroes(base: Base, tab: list[list[Posicao]]) -> list[dict]:
    compassos = [(n, _desenho(c, base.por_tempo)) for n, c in enumerate(por_compasso(base, tab), start=1) if c]
    grupos: list[list[tuple[int, frozenset]]] = []
    for numero, d in compassos:
        # Compara com todos os membros do grupo: um compasso parecido com a maioria entra.
        def nota(g):
            return sum(_parecido(d, m) for _, m in g) / len(g)
        alvo = max(grupos, key=nota, default=None)
        if alvo and nota(alvo) >= PARECIDO:
            alvo.append((numero, d))
        else:
            grupos.append([(numero, d)])

    repetidos = sorted((g for g in grupos if len(g) >= 2), key=lambda g: (-len(g), g[0][0]))
    out = []
    for i, g in enumerate(repetidos):
        # O modelo é o compasso mais parecido com os outros do grupo (o "do meio"), não uma média inventada.
        _, modelo = max(g, key=lambda m: sum(_parecido(m[1], o) for _, o in g))
        passos = sorted(modelo)
        out.append({
            "nome": chr(ord("A") + i),
            "texto": "-".join(dedos for _, dedos in passos),
            "passos": [{"slot": s, "dedos": dedos} for s, dedos in passos],
            "compassos": [n for n, _ in g],
        })
    return out
