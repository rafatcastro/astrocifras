from astrocifras.teoria import normalizar, sugerir_capo, transpor, usa_bemois


def test_normalizar_rotulos_do_madmom():
    assert normalizar("A:min") == "Am"
    assert normalizar("C:maj") == "C"
    assert normalizar("N") == "N"
    assert normalizar("A:min7") == "Am7"
    assert normalizar("C#:maj/5") == "C#"
    assert normalizar("G:7") == "G7"
    assert normalizar("F:maj7") == "F7M"
    assert normalizar("B:dim") == "B°"
    assert normalizar("X") == "N"  # rótulo desconhecido não derruba
    assert normalizar("") == "N"


def test_transpor():
    assert transpor("D", 2) == "E"
    assert transpor("A/C#", 1, bemois=True) == "Bb/D"
    assert transpor("Am7", -2) == "Gm7"
    assert transpor("B", 1) == "C"
    assert transpor("C", -1) == "B"
    assert transpor("Bb", 0) == "A#"
    assert transpor("Bb", 0, bemois=True) == "Bb"
    assert transpor("Db", 0) == "C#"  # sem bemóis, escreve em sustenido
    assert transpor("N", 5) == "N"


def test_usa_bemois():
    assert usa_bemois("F")
    assert usa_bemois("Bb")
    assert usa_bemois("Dm")
    assert not usa_bemois("D")
    assert not usa_bemois("Em")


def test_sugerir_capo():
    # Bm é pestana; com capo 7 vira G D Em C, tudo aberto.
    assert sugerir_capo(["D", "A", "Bm", "G"]) == (7, -7)
    # Tudo aberto: sem capo.
    assert sugerir_capo(["G", "D", "Em", "C"]) == (0, 0)
    assert sugerir_capo(["N"]) == (0, 0)
    assert sugerir_capo([]) == (0, 0)
