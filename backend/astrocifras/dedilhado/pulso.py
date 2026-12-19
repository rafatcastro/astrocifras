"""O pulso da música num nível só, para a grade e o andamento da partitura.

O rastreador de tempos fortes do madmom troca de nível no meio da música: em "Linda Demais" contou batidas de
0,5 s no primeiro minuto e de 1,0 s no resto. A grade mudava junto, os compassos do começo tinham metade da
duração e o player andava em outra velocidade que o vídeo. Aqui o nível é escolhido uma vez e as batidas são
refeitas nele; o compasso e o tempo forte saem de votos.
"""

from __future__ import annotations

import bisect
from collections import Counter
from statistics import median

# Uma nota é "fora da grade" se fica a mais que isso (em semicolcheias) da semicolcheia mais perto.
FORA = 0.3


def normalizar(tempos: list[float], referencia: float) -> list[float]:
    """As batidas num nível só: a que cai no meio (dobro do andamento) sai, a que falta (metade) é posta.

    O intervalo de referência acompanha o rubato: é a mediana dos últimos intervalos aceitos.
    """
    if not tempos:
        return []
    out = [tempos[0]]
    aceitos: list[float] = []
    local = referencia
    for t in tempos[1:]:
        d = t - out[-1]
        if d < 0.7 * local:
            continue
        n = max(1, round(d / local))
        anterior = out[-1]
        out += [anterior + d * k / n for k in range(1, n)]
        out.append(t)
        aceitos += [d / n] * n
        local = median(aceitos[-8:])
    return [round(t, 4) for t in out]


def _fora_da_grade(tempos: list[float], notas: list[float]) -> float:
    """Fração das notas que não cabem na semicolcheia desse pulso."""
    if len(tempos) < 2 or not notas:
        return 0.0
    fora = total = 0
    for t in notas:
        i = bisect.bisect_right(tempos, t) - 1
        if not 0 <= i < len(tempos) - 1:
            continue
        fase = (t - tempos[i]) / (tempos[i + 1] - tempos[i]) * 4
        total += 1
        fora += abs(fase - round(fase)) > FORA
    return fora / total if total else 0.0


def _perto(t: float, lista: list[float], tol: float) -> bool:
    i = bisect.bisect_left(lista, t)
    return any(0 <= j < len(lista) and abs(lista[j] - t) <= tol for j in (i - 1, i))


def pulso(
    rastreador: list[tuple[float, int]],
    batidas_cifra: list[float],
    trocas_de_acorde: list[float],
    notas: list[float],
) -> list[tuple[float, int]]:
    """(instante, posição no compasso) de cada batida, num nível só.

    rastreador: o que o DBNDownBeatTracking devolve. batidas_cifra: as batidas da cifra (outro rastreador, que
    se mantém num nível). trocas_de_acorde e notas: instantes, para os votos e para a escolha do nível.
    """
    if not rastreador:
        return []
    tempos_r = [t for t, _ in rastreador]
    fonte = batidas_cifra if len(batidas_cifra) >= 4 else tempos_r
    referencia = median(b - a for a, b in zip(fonte, fonte[1:])) if len(fonte) > 1 else 0.5

    # O nível das batidas da cifra é o de quem conta a música; metade dele se as notas pedirem fusas.
    tempos = normalizar(tempos_r, referencia)
    fora = _fora_da_grade(tempos, notas)
    if fora > 0.25:
        metade = normalizar(tempos_r, referencia / 2)
        if _fora_da_grade(metade, notas) < fora * 0.6:
            tempos, referencia = metade, referencia / 2
    if referencia < 0.3:  # mais de 200 bpm: é o dobro
        tempos, referencia = normalizar(tempos_r, referencia * 2), referencia * 2

    # Onde o rastreador estava no nível certo, os tempos fortes e o compasso dele valem.
    def no_nivel(j: int) -> bool:
        if j + 1 >= len(rastreador):
            j -= 1
        if j < 0:
            return False
        return 0.8 < (tempos_r[j + 1] - tempos_r[j]) / referencia < 1.25

    tamanhos = Counter(rastreador[j - 1][1] for j in range(1, len(rastreador)) if rastreador[j][1] == 1 and no_nivel(j))
    if not tamanhos:
        tamanhos = Counter(rastreador[j - 1][1] for j in range(1, len(rastreador)) if rastreador[j][1] == 1)
    tpc = tamanhos.most_common(1)[0][0] if tamanhos else 4
    if tpc not in (3, 4):
        tpc = 3 if tpc in (6, 9) else 4

    fortes_certos = [tempos_r[j] for j, (_, p) in enumerate(rastreador) if p == 1 and no_nivel(j)]
    fortes_outros = [tempos_r[j] for j, (_, p) in enumerate(rastreador) if p == 1 and not no_nivel(j)]
    trocas = sorted(trocas_de_acorde)
    votos = [0.0] * tpc
    tol = 0.15 * referencia
    for i, t in enumerate(tempos):
        if _perto(t, fortes_certos, tol):
            votos[i % tpc] += 2
        elif _perto(t, fortes_outros, tol):
            votos[i % tpc] += 0.5
        if _perto(t, trocas, tol):
            votos[i % tpc] += 1
    fase = max(range(tpc), key=lambda k: (votos[k], -k))
    return [(t, (i - fase) % tpc + 1) for i, t in enumerate(tempos)]
