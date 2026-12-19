import time

import pytest
from fastapi.testclient import TestClient

from astrocifras.banco import Banco
from astrocifras.dedilhado.grade import Base, Evento
from astrocifras.server import criar_app
from test_server import URL, _cifra_falsa, _esperar

VID = "dQw4w9WgXcQ"


def _base_falsa(url, avisar):
    eventos = [Evento(c * 16 + i * 2, [n], "D") for c in range(2) for i, n in enumerate([50, 57, 62, 66, 62, 57])]
    return Base(eventos, 4, 72.0, 32, [i * 0.125 for i in range(33)])


def _quebra(url, avisar):
    raise RuntimeError("basic-pitch caiu")


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    salvos = []
    monkeypatch.setattr("astrocifras.server._salvar_e_mostrar", lambda nome, dados: salvos.append((nome, dados)))

    def fazer(dedilhar):
        c = TestClient(criar_app(Banco(tmp_path / "app.db"), _cifra_falsa, dedilhar), base_url="http://127.0.0.1")
        c.salvos = salvos
        return c
    return fazer


def _esperar_dedilhado(c, capo=0):
    for _ in range(100):
        d = c.get(f"/api/dedilhado/{VID}?capo={capo}").json()
        if d["estado"] in ("pronto", "erro"):
            return d
        time.sleep(0.02)
    raise AssertionError("dedilhado não terminou")


def test_cifra_e_depois_dedilhado_no_mesmo_job(cliente):
    c = cliente(_base_falsa)
    _esperar(c, c.post("/api/jobs", json={"url": URL}).json()["job_id"])
    d = _esperar_dedilhado(c)
    assert d["padroes"][0]["texto"] == "P-I-M-A-M-I"
    assert "\\staff {score tabs}" in d["alphatex"]
    com_capo = c.get(f"/api/dedilhado/{VID}?capo=2").json()
    assert "\\capo 2" in com_capo["alphatex"]


def test_dedilhado_que_falha_nao_estraga_a_cifra(cliente):
    c = cliente(_quebra)
    j = _esperar(c, c.post("/api/jobs", json={"url": URL}).json()["job_id"])
    assert j["etapa"] == "pronto"
    assert c.get(f"/api/cifras/{VID}").status_code == 200
    d = _esperar_dedilhado(c)
    assert d["estado"] == "erro" and "basic-pitch" in d["mensagem"]


def test_musica_antiga_pede_o_dedilhado(cliente):
    c = cliente(None)  # sem dedilhado no job da cifra
    _esperar(c, c.post("/api/jobs", json={"url": URL}).json()["job_id"])
    assert c.get(f"/api/dedilhado/{VID}").json()["estado"] == "ausente"
    c2 = cliente(_base_falsa)
    j = c2.post(f"/api/dedilhado/{VID}").json()
    assert j["etapa"] in ("na fila", "dedilhado", "pronto")
    assert _esperar_dedilhado(c2)["estado"] == "pronto"


def test_sem_notas_fica_vazio(cliente):
    c = cliente(lambda url, avisar: Base([], 4, 72.0, 16, []))
    _esperar(c, c.post("/api/jobs", json={"url": URL}).json()["job_id"])
    d = _esperar_dedilhado(c)
    assert d["estado"] == "pronto" and d["vazio"] is True


def test_exportar(cliente):
    c = cliente(_base_falsa)
    _esperar(c, c.post("/api/jobs", json={"url": URL}).json()["job_id"])
    _esperar_dedilhado(c)
    assert c.post(f"/api/dedilhado/{VID}/exportar", json={"formato": "musicxml", "capo": 0}).status_code == 200
    assert c.post(f"/api/dedilhado/{VID}/exportar", json={"formato": "mid", "capo": 0}).status_code == 200
    assert c.post(f"/api/dedilhado/{VID}/exportar", json={"formato": "exe", "capo": 0}).status_code == 400
    nomes = [n for n, _ in c.salvos]
    assert nomes == ["Teste - dedilhado.musicxml", "Teste - dedilhado.mid"]
    assert c.salvos[1][1].startswith(b"MThd")


def test_musicxml_poe_a_cifra_so_onde_o_acorde_muda():
    from astrocifras.dedilhado.grade import Base, Evento
    from astrocifras.dedilhado.partitura import musicxml
    from astrocifras.dedilhado.tab import tablatura

    base = Base([Evento(s, [55], "G") for s in (0, 4, 8, 12)], 4, 80.0, 16, [])
    xml = musicxml(base, tablatura(base, 0), "x", 0).decode()
    assert xml.count("<harmony") == 1


def test_audio_so_das_faixas_conhecidas(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from astrocifras.banco import Banco
    from astrocifras.modelos import Cifra
    from astrocifras.server import criar_app

    monkeypatch.setenv("ASTROCIFRAS_DATA", str(tmp_path))
    banco = Banco(tmp_path / "app.db")
    banco.salvar(Cifra(video_id="abcdefghijk", titulo="t", tom="G", bpm=60, linhas=[], url="u"))
    pasta = tmp_path / "jobs" / "abcdefghijk"
    (pasta / "htdemucs/audio").mkdir(parents=True)
    (pasta / "htdemucs/audio/no_vocals.wav").write_bytes(b"RIFF....WAVE")
    c = TestClient(criar_app(banco, lambda *a: None), base_url="http://127.0.0.1")
    assert c.get("/api/dedilhado/abcdefghijk/audio?faixa=violao").content == b"RIFF....WAVE"
    assert c.get("/api/dedilhado/abcdefghijk/audio?faixa=original").status_code == 404
    assert c.get("/api/dedilhado/abcdefghijk/audio?faixa=../../app.db").status_code == 404
    assert c.get("/api/dedilhado/zzzzzzzzzzz/audio").status_code == 404


def test_dedilhado_de_versao_antiga_e_refeito(tmp_path):
    from fastapi.testclient import TestClient

    from astrocifras.banco import Banco
    from astrocifras.modelos import Cifra
    from astrocifras.server import criar_app

    banco = Banco(tmp_path / "app.db")
    banco.salvar(Cifra(video_id="abcdefghijk", titulo="t", tom="G", bpm=60, linhas=[], url="u"))
    banco.salvar_dedilhado("abcdefghijk", {"eventos": [], "tempos_por_compasso": 4, "bpm": 60, "total_slots": 0})
    pedidos = []
    c = TestClient(criar_app(banco, lambda *a: None, lambda url, avisar: pedidos.append(url)), base_url="http://127.0.0.1")
    assert c.get("/api/dedilhado/abcdefghijk").json()["estado"] == "gerando"
