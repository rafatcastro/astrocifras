from astrocifras.dedilhado.pulso import normalizar, pulso


def _rastreador(trechos):
    """Batidas (t, posição) como o madmom devolve: cada trecho com seu intervalo e compasso de 4."""
    out, t, p = [], 0.0, 1
    for intervalo, n in trechos:
        for _ in range(n):
            out.append((round(t, 3), p))
            t += intervalo
            p = p % 4 + 1
    return out


def test_normalizar_tira_a_batida_do_dobro_e_poe_a_que_falta():
    tempos = [0.0, 0.5, 1.0, 1.5, 2.0, 3.0, 5.0, 6.0]
    assert normalizar(tempos, 1.0) == [0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0]


def test_normalizar_acompanha_o_rubato():
    # O andamento cai devagar de 1,0 para 1,3 s: nada é tirado nem posto.
    tempos = [0.0]
    for k in range(12):
        tempos.append(tempos[-1] + 1.0 + 0.025 * k)
    assert normalizar(tempos, 1.0) == [round(t, 4) for t in tempos]


def test_pulso_do_caso_linda_demais():
    # 0–60 s contado no dobro (0,5 s, compasso de 2 s); depois certo (1,0 s, compasso de 4 s).
    rastreador = _rastreador([(0.5, 120), (1.0, 60)])
    batidas_cifra = [k * 1.0 for k in range(120)]
    trocas = [k * 4.0 for k in range(30)]  # o acorde muda no tempo forte
    out = pulso(rastreador, batidas_cifra, trocas, [])
    tempos = [t for t, _ in out]
    intervalos = [b - a for a, b in zip(tempos, tempos[1:])]
    assert max(intervalos) < 1.2 and min(intervalos) > 0.8
    fortes = [t for t, p in out if p == 1]
    assert all(abs(t / 4.0 - round(t / 4.0)) < 0.05 for t in fortes)
    assert max(p for _, p in out) == 4


def test_pulso_em_tres():
    rastreador = [(k * 0.8, k % 3 + 1) for k in range(60)]
    out = pulso(rastreador, [k * 0.8 for k in range(60)], [], [])
    assert max(p for _, p in out) == 3
    assert [p for _, p in out[:6]] == [1, 2, 3, 1, 2, 3]


def test_pulso_dobra_se_as_notas_pedem_mais_que_semicolcheia():
    # Batidas de 1,6 s (37 bpm) e notas a cada 0,2 s (fusas nesse nível): o pulso vira 0,8 s.
    rastreador = [(k * 1.6, k % 4 + 1) for k in range(30)]
    notas = [k * 0.2 for k in range(200)]
    out = pulso(rastreador, [k * 1.6 for k in range(30)], [], notas)
    tempos = [t for t, _ in out]
    assert abs(tempos[1] - tempos[0] - 0.8) < 0.01
