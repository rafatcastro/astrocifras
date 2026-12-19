from astrocifras.dedilhado.braco import molde, posicoes
from astrocifras.dedilhado.grade import Base, Evento
from astrocifras.dedilhado.padrao import padroes
from astrocifras.dedilhado.partitura import alphatex, midi, musicxml
from astrocifras.dedilhado.tab import por_compasso, tablatura


def _base(eventos, tpc=4):
    total = (max(e.slot for e in eventos) // (tpc * 4) + 1) * tpc * 4
    return Base(eventos, tpc, 72.0, total, [i * 0.125 for i in range(total + 1)])


def test_posicoes_de_uma_nota():
    assert set(posicoes(64, 0)) == {(1, 0), (2, 5), (3, 9), (4, 14)}
    assert (1, 0) in posicoes(66, 2)  # F#4 com capo 2 é a 1ª corda solta


def test_molde_de_d_e_de_g():
    assert molde("D") == {4: 0, 3: 2, 2: 3, 1: 2}
    assert molde("G") == {6: 3, 5: 2, 4: 0, 3: 0, 2: 0, 1: 3}
    assert molde("N") == {}


ARPEJO_D = [50, 57, 62, 66, 62, 57]  # P I M A M I


def _eventos_arpejo(compassos, acorde="D", notas=ARPEJO_D):
    return [Evento(c * 16 + i * 2, [n], acorde) for c in range(compassos) for i, n in enumerate(notas)]


def test_arpejo_de_d_cai_no_molde():
    base = _base(_eventos_arpejo(1))
    assert tablatura(base, 0) == [[(4, 0)], [(3, 2)], [(2, 3)], [(1, 2)], [(2, 3)], [(3, 2)]]


def test_capo_conta_a_casa_a_partir_dele():
    # Soa A com capo 2: a mão faz G. O Lá grave (A2) fica na 6ª corda, casa 3.
    base = _base([Evento(0, [45, 61], "A")])  # A2 e C#4
    assert tablatura(base, 2) == [[(6, 3), (2, 0)]]


def test_nota_grave_demais_para_o_capo_sobe_oitava():
    base = _base([Evento(0, [40], "E")])
    pos = tablatura(base, 5)[0]
    assert len(pos) == 1 and pos[0][1] >= 0


def test_uma_nota_por_corda_e_abertura_maxima():
    base = _base([Evento(0, [40, 45, 50, 55, 59, 64], "Em")])
    pos = tablatura(base, 0)[0]
    assert len({c for c, _ in pos}) == 6
    casas = [f for _, f in pos if f > 0]
    assert not casas or max(casas) - min(casas) <= 3


def test_padrao_que_se_repete():
    estranho = [Evento(4 * 16 + 0, [50, 66], "D")]
    base = _base(_eventos_arpejo(4) + estranho)
    tab = tablatura(base, 0)
    ps = padroes(base, tab)
    assert len(ps) == 1
    assert ps[0]["nome"] == "A"
    assert ps[0]["texto"] == "P-I-M-A-M-I"
    assert ps[0]["compassos"] == [1, 2, 3, 4]


def test_compassos_vazios_do_comeco_saem():
    base = _base([Evento(32 + e.slot, e.notas, e.acorde) for e in _eventos_arpejo(1)])
    assert len(por_compasso(base, tablatura(base, 0))) == 1


def test_alphatex():
    base = _base(_eventos_arpejo(1))
    tex = alphatex(base, tablatura(base, 0), 'Linda "Demais"', 0)
    assert '\\title "Linda \\"Demais\\""' in tex
    assert "\\staff {score tabs}" in tex
    assert "\\capo" not in tex
    assert "\\ts (4 4)" in tex
    assert "0.4.8" in tex and "2.1.8" in tex
    assert '{txt "D"}' in tex
    com_capo = alphatex(base, tablatura(base, 2), "x", 2)
    assert "\\capo 2" in com_capo
    assert '{txt "C"}' in com_capo  # o nome do acorde é o da forma (D com capo 2 = forma de C)


def test_musicxml_e_midi():
    base = _base(_eventos_arpejo(2))
    tab = tablatura(base, 0)
    assert b"<score-partwise" in musicxml(base, tab, "Teste", 0)
    assert midi(base).startswith(b"MThd")


def test_padrao_tolera_o_ruido_da_transcricao():
    # Compassos de verdade de "Linda Demais" (21, 27, 28): o mesmo esqueleto P . P . M I com tropeços.
    P, I, M, A = 50, 55, 59, 64  # notas que caem nas cordas 4, 3, 2, 1 no molde de G
    compassos = [
        [(0, P), (4, P), (8, M), (10, I)],
        [(0, P), (4, P), (8, M), (10, I), (15, I), (15, M)],
        [(0, A), (4, P), (8, M), (10, I), (12, P), (15, P)],
        [(0, P), (5, P), (8, M), (11, I)],
    ]
    eventos = []
    for c, notas in enumerate(compassos):
        por_slot = {}
        for slot, m in notas:
            por_slot.setdefault(slot, []).append(m)
        eventos += [Evento(c * 16 + slot, sorted(ms), "G") for slot, ms in sorted(por_slot.items())]
    base = _base(eventos)
    ps = padroes(base, tablatura(base, 0))
    assert ps[0]["compassos"] == [1, 2, 3, 4]
    assert ps[0]["texto"] == "P-P-M-I"
