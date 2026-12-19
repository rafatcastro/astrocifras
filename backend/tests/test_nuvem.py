import pytest

from astrocifras.banco import Banco
from astrocifras.modelos import Cifra
from astrocifras.nuvem import ConfigFirebase, ErroNuvem, Nuvem

from firestore_falso import FirebaseFalso

CONFIG = ConfigFirebase("chave", "projeto", "projeto.firebaseapp.com", "app")


def _cifra(titulo="Música"):
    return Cifra(video_id="abcdefghijk", titulo=titulo, tom="G", bpm=60, linhas=[], url="u")


def test_login_falso_e_recusado(tmp_path):
    nuvem = Nuvem(Banco(tmp_path / "a.db"), CONFIG, FirebaseFalso())
    with pytest.raises(ErroNuvem):
        nuvem.entrar("tok-forjado", "r")
    assert nuvem.sessao is None


def test_duas_maquinas_na_mesma_conta(tmp_path):
    fb = FirebaseFalso()
    casa, trabalho = Banco(tmp_path / "casa.db"), Banco(tmp_path / "trab.db")
    n_casa, n_trab = Nuvem(casa, CONFIG, fb), Nuvem(trabalho, CONFIG, fb)

    casa.salvar(_cifra())
    casa.salvar_preferencias("abcdefghijk", {"capo": 3, "semitons": 0})
    n_casa.entrar("tok-1", "r1")  # entrar sobe o que já estava na máquina
    n_casa.sincronizar()
    assert n_casa.erro is None and casa.fila() == []

    n_trab.entrar("tok-1", "r2")
    n_trab.sincronizar()
    assert trabalho.obter("abcdefghijk").titulo == "Música"
    assert trabalho.preferencias("abcdefghijk") == {"capo": 3, "semitons": 0}

    # Corrigida no trabalho, chega em casa; apagada em casa, some no trabalho.
    trabalho.editar(_cifra("Corrigida"))
    n_trab.sincronizar()
    n_casa.sincronizar()
    assert casa.obter("abcdefghijk").titulo == "Corrigida"
    casa.apagar("abcdefghijk")
    n_casa.sincronizar()
    n_trab.sincronizar()
    assert trabalho.obter("abcdefghijk") is None
    assert trabalho.mudancas_remotas >= 2


def test_sem_rede_guarda_o_erro_e_tenta_depois(tmp_path):
    fb = FirebaseFalso()
    banco = Banco(tmp_path / "a.db")
    nuvem = Nuvem(banco, CONFIG, fb)
    nuvem.entrar("tok-1", "r")
    banco.salvar(_cifra())

    def caiu(*_):
        raise OSError("sem rede")

    nuvem._pedir = caiu
    nuvem.sincronizar()
    assert nuvem.erro and banco.fila() == [("cifras", "abcdefghijk")]
    nuvem._pedir = fb
    nuvem.sincronizar()
    assert nuvem.erro is None and banco.fila() == []


def test_token_vencido_e_renovado(tmp_path):
    fb = FirebaseFalso()
    banco = Banco(tmp_path / "a.db")
    nuvem = Nuvem(banco, CONFIG, fb)
    nuvem.entrar("tok-1", "r")
    s = banco.config("nuvem.sessao")
    s["expira"] = 0
    banco.config("nuvem.sessao", s)
    banco.salvar(_cifra())
    nuvem.sincronizar()
    assert nuvem.erro is None
    assert any("securetoken" in u for _, u in fb.pedidos)
