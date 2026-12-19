from astrocifras.banco import Banco
from astrocifras.modelos import Cifra


def _cifra(vid="abcdefghijk", titulo="Música"):
    return Cifra(video_id=vid, titulo=titulo, tom="G", bpm=60, linhas=[], url="u")


def test_gravacao_local_entra_na_fila(tmp_path):
    b = Banco(tmp_path / "a.db")
    b.salvar(_cifra())
    b.salvar_dedilhado("abcdefghijk", {"eventos": []})
    b.erro_dedilhado("zzzzzzzzzzz", "falhou")  # erro não vai para a conta
    b.salvar_preferencias("abcdefghijk", {"capo": 2, "semitons": 0})
    assert sorted(b.fila()) == [("cifras", "abcdefghijk"), ("dedilhados", "abcdefghijk"), ("preferencias", "abcdefghijk")]
    doc = b.documento("cifras", "abcdefghijk")
    assert doc["apagado"] is False and doc["dados"]["cifra"]["titulo"] == "Música" and doc["alterado_em"] > 0
    assert b.preferencias("abcdefghijk") == {"capo": 2, "semitons": 0}


def test_apagar_deixa_lapide(tmp_path):
    b = Banco(tmp_path / "a.db")
    b.salvar(_cifra())
    for c, i in b.fila():
        b.tirar_da_fila(c, i)
    b.apagar("abcdefghijk")
    assert ("cifras", "abcdefghijk") in b.fila()
    assert b.documento("cifras", "abcdefghijk")["apagado"] is True


def test_remoto_mais_novo_vale_e_nao_volta_para_a_fila(tmp_path):
    b = Banco(tmp_path / "a.db")
    b.salvar(_cifra(titulo="Local"))
    local = b.documento("cifras", "abcdefghijk")["alterado_em"]
    for c, i in b.fila():
        b.tirar_da_fila(c, i)
    dados = {"cifra": _cifra(titulo="Da conta").to_dict(), "criado_em": local - 10, "editado_em": local + 5}
    assert b.aplicar_remoto("cifras", "abcdefghijk", dados, local + 5) is True
    assert b.obter("abcdefghijk").titulo == "Da conta"
    assert b.fila() == []
    # Mais velho que o local: não muda nada.
    velho = {"cifra": _cifra(titulo="Velha").to_dict(), "criado_em": 1.0, "editado_em": None}
    assert b.aplicar_remoto("cifras", "abcdefghijk", velho, 1.0) is False
    assert b.obter("abcdefghijk").titulo == "Da conta"


def test_lapide_remota_apaga_e_remoto_nao_ressuscita_o_apagado_depois(tmp_path):
    b = Banco(tmp_path / "a.db")
    b.salvar(_cifra())
    t = b.documento("cifras", "abcdefghijk")["alterado_em"]
    assert b.aplicar_remoto("cifras", "abcdefghijk", None, t + 1) is True
    assert b.obter("abcdefghijk") is None
    dados = {"cifra": _cifra().to_dict(), "criado_em": t, "editado_em": None}
    assert b.aplicar_remoto("cifras", "abcdefghijk", dados, t) is False


def test_enfileirar_tudo_e_config(tmp_path):
    b = Banco(tmp_path / "a.db")
    b.salvar(_cifra())
    for c, i in b.fila():
        b.tirar_da_fila(c, i)
    b.enfileirar_tudo()
    assert b.fila() == [("cifras", "abcdefghijk")]
    b.config("nuvem.sessao", {"uid": "u1"})
    assert b.config("nuvem.sessao") == {"uid": "u1"}
    b.config("nuvem.sessao", None)
    assert b.config("nuvem.sessao") is None
