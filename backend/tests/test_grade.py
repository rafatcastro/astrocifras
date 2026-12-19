from astrocifras.dedilhado.grade import fazer_grade, quantizar
from astrocifras.dedilhado.notas import Nota, limpar
from astrocifras.modelos import SegmentoAcorde as S


def test_limpar_tira_fora_do_violao_fraca_curta_e_junta_repetida():
    notas = [
        (0.0, 0.5, 30, 0.9),    # grave demais
        (0.0, 0.5, 60, 0.2),    # fraca
        (0.0, 0.03, 62, 0.9),   # curta
        (1.0, 1.2, 64, 0.8),
        (1.21, 1.6, 64, 0.6),   # a mesma, colada: junta
        (2.0, 2.5, 67, 0.7),
    ]
    assert limpar(notas) == [Nota(1.0, 1.6, 64, 0.8), Nota(2.0, 2.5, 67, 0.7)]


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
