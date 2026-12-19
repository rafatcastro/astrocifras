from astrocifras.dedilhado.grade import fazer_grade, quantizar
from astrocifras.dedilhado.notas import Nota, limpar
from astrocifras.modelos import SegmentoAcorde as S


def test_limpar_tira_fora_do_violao_fraca_e_curta():
    notas = [
        (0.0, 0.5, 30, 0.9),    # grave demais
        (0.0, 0.5, 60, 0.2),    # fraca
        (0.0, 0.03, 62, 0.9),   # curta
        (1.0, 1.2, 64, 0.8),
        (2.0, 2.5, 67, 0.7),
    ]
    assert limpar(notas) == [Nota(1.0, 1.2, 64, 0.8), Nota(2.0, 2.5, 67, 0.7)]


def test_grade_de_semicolcheias_comeca_no_tempo_forte():
    # batidas a cada 0,5 s; tempo forte no 1.0 (posição 1), compasso de 4
    batidas = [(0.5, 4), (1.0, 1), (1.5, 2), (2.0, 3), (2.5, 4), (3.0, 1)]
    g = fazer_grade(batidas, inicio_musica=0.0)
    assert g.tempos_por_compasso == 4
    # recua um compasso inteiro para caber a anacruse
    assert g.tempos[0] == -1.0
    assert g.tempos[1] - g.tempos[0] == 0.125
    assert g.indice_do(1.0) == 16


def test_compasso_de_tres():
    batidas = [(t * 0.5, (i % 3) + 1) for i, t in enumerate(range(0, 12))]
    assert fazer_grade(batidas, 0.0).tempos_por_compasso == 3


def test_quantizar_junta_no_mesmo_ponto_e_poe_o_acorde():
    batidas = [(t * 0.5, (i % 4) + 1) for i, t in enumerate(range(0, 9))]
    g = fazer_grade(batidas, 0.0)
    notas = [Nota(0.01, 0.4, 50, 0.7), Nota(0.03, 0.4, 57, 0.6), Nota(0.13, 0.4, 62, 0.6)]
    base = quantizar(notas, g, [S(0, 4, "D")])
    assert [(e.slot, e.notas, e.acorde) for e in base.eventos] == [(0, [50, 57], "D"), (1, [62], "D")]
    assert base.slots_por_compasso == 16


def test_no_maximo_seis_notas_por_ponto():
    batidas = [(t * 0.5, (i % 4) + 1) for i, t in enumerate(range(0, 9))]
    g = fazer_grade(batidas, 0.0)
    notas = [Nota(0.0, 0.4, 40 + i * 3, 0.4 + i * 0.05) for i in range(8)]
    base = quantizar(notas, g, [])
    assert base.eventos[0].notas == sorted(40 + i * 3 for i in range(2, 8))


def test_limpar_retoque_da_mesma_nota_e_nota_nova():
    from astrocifras.dedilhado.notas import limpar

    # A corda tocada de novo enquanto ainda soava (o basic-pitch sobrepõe) são duas notas.
    sobrepostas = limpar([(0.0, 1.0, 55, 0.6), (0.5, 1.2, 55, 0.6)])
    assert [(n.inicio, n.fim) for n in sobrepostas] == [(0.0, 0.5), (0.5, 1.2)]
    # Logo depois do fim (20 ms) também: é outro toque, não a mesma nota partida.
    seguidas = limpar([(0.0, 1.0, 55, 0.6), (1.02, 1.5, 55, 0.6)])
    assert len(seguidas) == 2


def test_quantizar_guarda_duracao_forca_e_arpejo():
    from astrocifras.dedilhado.grade import Grade, quantizar
    from astrocifras.dedilhado.notas import Nota

    grade = Grade([k * 0.25 for k in range(33)], 4)  # semicolcheia de 0,25 s
    notas = [
        Nota(0.00, 0.20, 50, 0.4),  # curta: menos de uma semicolcheia depois do ataque
        Nota(1.00, 2.00, 43, 0.8), Nota(1.02, 2.00, 47, 0.7), Nota(1.05, 2.00, 50, 0.7),  # arpejo do grave ao agudo
        Nota(3.00, 3.50, 64, 0.5), Nota(3.02, 3.50, 59, 0.5), Nota(3.05, 3.50, 55, 0.5),  # do agudo ao grave
    ]
    base = quantizar(notas, grade, [])
    curta, para_baixo, para_cima = base.eventos
    assert curta.fim == 1 and curta.arpejo == ""
    assert para_baixo.slot == 4 and para_baixo.fim == 8 and para_baixo.arpejo == "d" and para_baixo.forca == 0.8
    assert para_cima.arpejo == "u"
    assert base.to_dict()["versao"] == 2


def test_ataques_rapidos_no_mesmo_ponto_viram_fusas():
    from astrocifras.dedilhado.grade import Grade, quantizar

    # Grade em fusas (8 por tempo) de 0,125 s; semicolcheia de 0,25 s.
    grade = Grade([k * 0.125 for k in range(65)], 4, por_tempo=8)
    notas = [
        Nota(0.98, 1.5, 50, 0.6),            # quase na semicolcheia 4 (fusa 8)
        Nota(1.12, 1.5, 62, 0.6),            # 140 ms depois, ainda perto da mesma semicolcheia: vira a fusa 9
        Nota(2.07, 2.5, 55, 0.6),            # sozinha e um pouco fora: fica na semicolcheia (fusa 16), não na 17
    ]
    base = quantizar(notas, grade, [])
    assert [(e.slot, e.notas) for e in base.eventos] == [(8, [50]), (9, [62]), (16, [55])]
    assert base.slots_por_compasso == 32
