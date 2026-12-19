from astrocifras.alinhar import cifra_em_texto, limpar, montar_linhas, quantizar
from astrocifras.modelos import Cifra, Linha, Palavra, SegmentoAcorde as S


def test_limpar_junta_vizinhos_iguais_e_tira_curtos():
    segs = [S(0, 1, "D"), S(1, 2, "D"), S(2, 2.2, "E"), S(2.2, 4, "A")]
    assert limpar(segs) == [S(0, 2.2, "D"), S(2.2, 4, "A")]


def test_limpar_curto_entre_iguais_some_e_junta():
    segs = [S(0, 2, "D"), S(2, 2.3, "G"), S(2.3, 4, "D")]
    assert limpar(segs) == [S(0, 4, "D")]


def test_quantizar_puxa_para_a_batida_mais_proxima():
    segs = [S(0, 2.13, "D"), S(2.13, 5, "A")]
    out = quantizar(segs, [0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0])
    assert out == [S(0, 2.0, "D"), S(2.0, 5, "A")]


def test_quantizar_sem_batidas_nao_mexe():
    segs = [S(0, 2.13, "D"), S(2.13, 5, "A")]
    assert quantizar(segs, []) == segs


def _palavras(texto, inicio, passo=0.5):
    return [Palavra(p, inicio + i * passo, inicio + i * passo + 0.4) for i, p in enumerate(texto.split())]


def test_acorde_marcado_no_caractere_da_palavra():
    palavras = _palavras("eu te amo demais", 10.0)  # eu 10.0, te 10.5, amo 11.0, demais 11.5
    segs = [S(9.0, 11.0, "D"), S(11.0, 13.0, "A")]
    linhas = montar_linhas(palavras, segs)
    letra = [l for l in linhas if l.texto]
    assert letra[0].texto == "eu te amo demais"
    assert letra[0].acordes == [(0, "D"), (6, "A")]


def test_pausa_quebra_linha():
    palavras = _palavras("primeira linha", 10.0) + _palavras("segunda linha", 13.0)
    segs = [S(9.5, 20, "G")]
    letra = [l for l in montar_linhas(palavras, segs) if l.texto]
    assert [l.texto for l in letra] == ["primeira linha", "segunda linha"]


def test_intro_sem_voz_vira_linha_de_acordes():
    palavras = _palavras("agora canta", 12.0)
    segs = [S(0, 3, "D"), S(3, 6, "A"), S(6, 9, "Bm"), S(9, 14, "G")]
    linhas = montar_linhas(palavras, segs)
    assert linhas[0].secao == "Intro"
    assert linhas[0].texto == ""
    assert [a for _, a in linhas[0].acordes] == ["D", "A", "Bm", "G"]


def test_sem_palavras_so_acordes():
    segs = [S(i * 2, i * 2 + 2, c) for i, c in enumerate(["D", "A", "Bm", "G"] * 3)]
    linhas = montar_linhas([], segs)
    assert linhas and all(l.texto == "" for l in linhas)
    assert [a for l in linhas for _, a in l.acordes][:4] == ["D", "A", "Bm", "G"]


def test_cifra_em_texto():
    cifra = Cifra(
        video_id="x", titulo="Linda Demais", tom="D", bpm=90.0,
        linhas=[
            Linha(texto="", acordes=[(0, "D"), (3, "A")], secao="Intro"),
            Linha(texto="eu te amo", acordes=[(0, "D"), (6, "A")]),
        ],
    )
    texto = cifra_em_texto(cifra)
    assert "Linda Demais" in texto
    assert "Tom: D" in texto
    assert "[Intro] D  A" in texto
    assert "D     A\neu te amo" in texto


def test_cifra_ida_e_volta_em_dict():
    cifra = Cifra(video_id="x", titulo="t", tom="D", bpm=90.0, linhas=[Linha("a", [(0, "D")])])
    assert Cifra.from_dict(cifra.to_dict()) == cifra


def test_maiuscula_comeca_frase_nova():
    palavras = _palavras("Vem fazer diferente O que mais ninguém faz Faz parte de mim", 10.0, passo=0.3)
    letra = [l.texto for l in montar_linhas(palavras, [S(9, 20, "G")]) if l.texto]
    assert letra == ["Vem fazer diferente", "O que mais ninguém faz", "Faz parte de mim"]
