"""[11] Em que corda e casa cada nota fica.

No dedilhado a mão esquerda quase sempre segura o acorde e a direita escolhe as cordas, então o molde do acorde
do momento manda. O que não cabe no molde (passagem, baixo caminhando) vai pelo caminho mais barato (Viterbi):
pouco salto de região, pouca abertura, casa baixa.
"""

from __future__ import annotations

from itertools import product

from ..teoria import transpor
from .braco import alcance, molde, posicoes
from .grade import Base, Evento

Posicao = tuple[int, int]  # (corda, casa)
ABERTURA_MAX = 3  # da casa mais baixa à mais alta presas: 4 casas
CANDIDATOS = 12


def _no_alcance(midi: int, capo: int) -> int:
    baixo, alto = alcance(capo)
    while midi < baixo:
        midi += 12
    while midi > alto:
        midi -= 12
    return midi


def _custo_local(posicao: tuple[Posicao, ...], forma: dict[int, int]) -> float:
    custo = 0.0
    for corda, casa in posicao:
        if forma.get(corda) == casa:
            continue
        custo += 0.5 if casa == 0 else 1.5 + 0.1 * casa
    presas = [c for _, c in posicao if c > 0]
    if presas:
        custo += 0.3 * (max(presas) - min(presas)) + 0.05 * min(presas)
    return custo


def _centro(posicao: tuple[Posicao, ...]) -> float | None:
    presas = [c for _, c in posicao if c > 0]
    return sum(presas) / len(presas) if presas else None


def _candidatos(notas: list[int], forma: dict[int, int], capo: int) -> list[tuple[Posicao, ...]]:
    notas = sorted({_no_alcance(n, capo) for n in notas})
    while notas:
        opcoes = [posicoes(n, capo) for n in notas]
        validos = []
        for combo in product(*opcoes):
            cordas = [c for c, _ in combo]
            if len(set(cordas)) != len(cordas):
                continue
            presas = [f for _, f in combo if f > 0]
            if presas and max(presas) - min(presas) > ABERTURA_MAX:
                continue
            validos.append(tuple(combo))
        if validos:
            validos.sort(key=lambda p: _custo_local(p, forma))
            return validos[:CANDIDATOS]
        notas = notas[:-1]  # impossível de montar: larga a mais aguda (a mais provável de ser harmônico)
    return [()]


def tablatura(base: Base, capo: int = 0) -> list[list[Posicao]]:
    if not base.eventos:
        return []
    camadas = []
    for e in base.eventos:
        forma = molde(transpor(e.acorde, -capo)) if e.acorde != "N" else {}
        camadas.append([(p, _custo_local(p, forma)) for p in _candidatos(e.notas, forma, capo)])

    # Viterbi: custo acumulado e de onde veio, camada a camada.
    acumulado = [c for _, c in camadas[0]]
    veio: list[list[int]] = []
    for anterior, atual in zip(camadas, camadas[1:]):
        novo, origem = [], []
        for p, local in atual:
            centro = _centro(p)
            melhor, de = float("inf"), 0
            for i, (q, _) in enumerate(anterior):
                ca = _centro(q)
                salto = 0.0 if centro is None or ca is None else 0.4 * abs(centro - ca)
                total = acumulado[i] + salto
                if total < melhor:
                    melhor, de = total, i
            novo.append(melhor + local)
            origem.append(de)
        acumulado = novo
        veio.append(origem)

    i = min(range(len(acumulado)), key=acumulado.__getitem__)
    escolha = [i]
    for origem in reversed(veio):
        i = origem[i]
        escolha.append(i)
    escolha.reverse()
    return [sorted(camadas[k][j][0], key=lambda pc: -pc[0]) for k, j in enumerate(escolha)]


def compassos_tocados(base: Base, tab: list[list[Posicao]]) -> list[tuple[int, list[tuple[int, list[Posicao], Evento]]]]:
    """(índice do compasso na grade, [(ponto no compasso, posições, evento)]) do primeiro ao último compasso com
    algo tocado. O índice na grade dá o instante do compasso (andamento e sincronia com o vídeo)."""
    spc = base.slots_por_compasso
    compassos: dict[int, list] = {}
    for e, pos in zip(base.eventos, tab):
        if pos:
            compassos.setdefault(e.slot // spc, []).append((e.slot % spc, list(pos), e))
    if not compassos:
        return []
    primeiro, ultimo = min(compassos), max(compassos)
    return [(b, compassos.get(b, [])) for b in range(primeiro, ultimo + 1)]


def por_compasso(base: Base, tab: list[list[Posicao]]) -> list[list[tuple[int, list[Posicao], str]]]:
    """Os compassos com algo tocado, do primeiro ao último (os vazios das pontas saem): (ponto, posições, acorde)."""
    return [[(s, pos, e.acorde) for s, pos, e in c] for _, c in compassos_tocados(base, tab)]
