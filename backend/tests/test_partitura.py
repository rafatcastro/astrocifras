import re

from astrocifras.dedilhado.grade import Base, Evento
from astrocifras.dedilhado.partitura import alphatex, midi, musicxml, sincronia
from astrocifras.dedilhado.tab import tablatura


def _corpo(tex: str) -> list[str]:
    """Os compassos do alphaTex, sem o cabeçalho."""
    return [c.strip() for c in tex.split("\\ts (4 4)\n", 1)[1].split("|")]


def _base(eventos, tempos, por_tempo=4):
    return Base(eventos, 4, 0.0, len(tempos) - 1, tempos, por_tempo)


def test_andamento_por_compasso_segue_o_video():
    # Compasso 1 a 120 bpm (semicolcheia de 0,125 s), compasso 2 a 96 bpm (0,15625 s).
    tempos = [k * 0.125 for k in range(17)] + [2.0 + k * 0.15625 for k in range(1, 17)]
    base = _base([Evento(0, [55], "G", 4), Evento(16, [55], "G", 20)], tempos)
    tex = alphatex(base, tablatura(base, 0), "x")
    assert "\\tempo 120" in tex
    corpo = _corpo(tex)
    assert corpo[1].startswith("\\tempo 96")
    assert "\\tempo" not in corpo[0]
    assert sincronia(base, tablatura(base, 0)) == [
        {"compasso": 0, "posicao": 0.0, "ms": 0}, {"compasso": 1, "posicao": 0.0, "ms": 2000},
    ]


def test_sincronia_da_anacruse_antes_do_video():
    tempos = [-1.0 + k * 0.125 for k in range(33)]
    base = _base([Evento(12, [55], "G", 16), Evento(16, [55], "G", 20)], tempos)
    assert sincronia(base, tablatura(base, 0))[0] == {"compasso": 0, "posicao": 0.5, "ms": 0}


def test_rubato_pequeno_nao_enche_de_andamento():
    tempos = [k * 0.125 for k in range(17)] + [2.0 + k * 0.127 for k in range(1, 17)]  # 118 bpm: menos de 3%
    base = _base([Evento(0, [55], "G", 4), Evento(16, [55], "G", 20)], tempos)
    assert "\\tempo" not in _corpo(alphatex(base, tablatura(base, 0), "x"))[1]


def test_duracao_real_pontuada_e_pausa():
    tempos = [k * 0.125 for k in range(17)]
    # Soa 3 semicolcheias (colcheia pontuada) e para; a próxima vem na semicolcheia 8.
    base = _base([Evento(0, [55], "G", 3), Evento(8, [55], "G", 16)], tempos)
    corpo = _corpo(alphatex(base, tablatura(base, 0), "x"))[0]
    assert re.match(r"0\.3\.8 \{d[ }]", corpo), corpo
    assert "r.4 " in corpo and "0.3.2" in corpo


def test_arpejo_e_dinamica():
    tempos = [k * 0.125 for k in range(16 * 8 + 1)]
    eventos = [Evento(0, [43, 47, 50], "G", 16, 0.9, "d")]
    eventos += [Evento(c * 16, [55], "G", c * 16 + 16, 0.9) for c in range(1, 4)]
    eventos += [Evento(c * 16, [55], "G", c * 16 + 16, 0.2) for c in range(4, 8)]
    base = _base(eventos, tempos)
    corpo = _corpo(alphatex(base, tablatura(base, 0), "x"))
    assert "bd" in corpo[0] and "dy f" in corpo[0]
    assert "dy p" in " ".join(corpo[4:])
    assert sum("dy" in c for c in corpo) <= 4  # muda por degraus, sem ir e voltar


def test_fusas_numa_grade_de_fusas():
    tempos = [k * 0.0625 for k in range(33)]
    base = _base([Evento(0, [55], "G", 1), Evento(1, [57], "G", 8), Evento(8, [55], "G", 32)], tempos, por_tempo=8)
    corpo = _corpo(alphatex(base, tablatura(base, 0), "x"))[0]
    assert corpo.startswith("0.3.32 ") and ".2 {d" in corpo or ".4 {d" in corpo, corpo


def test_midi_toca_nos_tempos_reais_com_a_forca():
    import pretty_midi
    import io

    tempos = [k * 0.125 for k in range(17)] + [2.0 + k * 0.25 for k in range(1, 17)]
    base = _base([Evento(0, [55], "G", 4, 0.9), Evento(16, [57], "G", 20, 0.2)], tempos)
    pm = pretty_midi.PrettyMIDI(io.BytesIO(midi(base)))
    a, b = pm.instruments[0].notes
    assert abs(b.start - 2.0) < 0.02 and abs(b.end - 3.0) < 0.02
    assert a.velocity > b.velocity


def test_musicxml_com_andamento_e_dinamica():
    tempos = [k * 0.125 for k in range(17)] + [2.0 + k * 0.25 for k in range(1, 17)]
    base = _base([Evento(0, [55], "G", 4, 0.9), Evento(16, [57], "G", 20, 0.2)], tempos)
    xml = musicxml(base, tablatura(base, 0), "x").decode()
    assert xml.count("<per-minute>") == 2 or xml.count("<sound tempo") >= 2
    assert "<dynamics" in xml
