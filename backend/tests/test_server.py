import time

import pytest
from fastapi.testclient import TestClient

from astrocifras.banco import Banco
from astrocifras.modelos import Cifra, Linha
from astrocifras.server import criar_app

URL = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"


def _cifra_falsa(url, avisar):
    for e in ("baixando", "separando", "acordes", "letra", "alinhando"):
        avisar(e)
    return Cifra(video_id="dQw4w9WgXcQ", titulo="Teste", tom="D", bpm=90, linhas=[Linha("eu", [(0, "D")])], url=url)


def _quebra(url, avisar):
    avisar("baixando")
    raise RuntimeError("Vídeo indisponível")


@pytest.fixture
def cliente(tmp_path):
    def fazer(rodar):
        return TestClient(criar_app(Banco(tmp_path / "app.db"), rodar), base_url="http://127.0.0.1")
    return fazer


def _esperar(c, job_id):
    for _ in range(100):
        j = c.get(f"/api/jobs/{job_id}").json()
        if j["etapa"] in ("pronto", "erro"):
            return j
        time.sleep(0.02)
    raise AssertionError("job não terminou")


def test_job_chega_a_pronto_e_cifra_fica_salva(cliente):
    c = cliente(_cifra_falsa)
    r = c.post("/api/jobs", json={"url": URL})
    assert r.status_code == 200
    assert _esperar(c, r.json()["job_id"])["etapa"] == "pronto"
    cifra = c.get("/api/cifras/dQw4w9WgXcQ").json()
    assert cifra["titulo"] == "Teste" and cifra["linhas"][0]["acordes"] == [[0, "D"]]
    assert [x["video_id"] for x in c.get("/api/cifras").json()] == ["dQw4w9WgXcQ"]


def test_mesmo_video_devolve_pronto_sem_reprocessar(cliente):
    chamadas = []
    def rodar(url, avisar):
        chamadas.append(url)
        return _cifra_falsa(url, avisar)
    c = cliente(rodar)
    _esperar(c, c.post("/api/jobs", json={"url": URL}).json()["job_id"])
    r = c.post("/api/jobs", json={"url": "https://youtu.be/dQw4w9WgXcQ?t=3"}).json()
    assert r["etapa"] == "pronto" and r["video_id"] == "dQw4w9WgXcQ"
    assert len(chamadas) == 1


def test_erro_no_pipeline_vira_job_com_mensagem(cliente):
    c = cliente(_quebra)
    j = _esperar(c, c.post("/api/jobs", json={"url": URL}).json()["job_id"])
    assert j["etapa"] == "erro" and "indisponível" in j["mensagem"]
    assert c.get("/api/saude").status_code == 200  # o servidor segue de pé


def test_link_invalido_400(cliente):
    c = cliente(_cifra_falsa)
    assert c.post("/api/jobs", json={"url": "https://vimeo.com/1"}).status_code == 400


def test_editar_e_apagar(cliente):
    c = cliente(_cifra_falsa)
    _esperar(c, c.post("/api/jobs", json={"url": URL}).json()["job_id"])
    cifra = c.get("/api/cifras/dQw4w9WgXcQ").json()
    cifra["linhas"][0]["texto"] = "eu corrigido"
    assert c.put("/api/cifras/dQw4w9WgXcQ", json=cifra).status_code == 200
    assert c.get("/api/cifras/dQw4w9WgXcQ").json()["linhas"][0]["texto"] == "eu corrigido"
    assert c.delete("/api/cifras/dQw4w9WgXcQ").status_code == 200
    assert c.get("/api/cifras/dQw4w9WgXcQ").status_code == 404


def test_host_de_fora_recusado(cliente):
    c = cliente(_cifra_falsa)
    assert c.get("/api/saude", headers={"host": "evil.example"}).status_code == 403


def test_abrir_so_aceita_youtube(cliente, monkeypatch):
    abertos = []
    monkeypatch.setattr("astrocifras.server._abrir_no_navegador", abertos.append)
    c = cliente(_cifra_falsa)
    assert c.post("/api/abrir", json={"url": URL}).status_code == 200
    assert c.post("/api/abrir", json={"url": "file:///etc/passwd"}).status_code == 400
    assert abertos == ["https://www.youtube.com/watch?v=dQw4w9WgXcQ"]


def test_job_usa_o_link_montado_pelo_id(cliente):
    urls = []
    def rodar(url, avisar):
        urls.append(url)
        return _cifra_falsa(url, avisar)
    c = cliente(rodar)
    j = c.post("/api/jobs", json={"url": "https://outro.site/?x=youtube.com/watch?v=dQw4w9WgXcQ"}).json()
    _esperar(c, j["job_id"])
    assert urls == ["https://www.youtube.com/watch?v=dQw4w9WgXcQ"]


def test_erro_do_ytdlp_em_portugues(cliente):
    def privado(url, avisar):
        raise RuntimeError("ERROR: [youtube] dQw4w9WgXcQ: Private video. Sign in if you've been granted access")
    c = cliente(privado)
    j = _esperar(c, c.post("/api/jobs", json={"url": URL}).json()["job_id"])
    assert j["mensagem"] == "Esse vídeo é privado."
