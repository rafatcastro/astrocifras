from fastapi.testclient import TestClient
from firestore_falso import FirebaseFalso

from astrocifras.banco import Banco
from astrocifras.nuvem import ConfigFirebase, Nuvem
from astrocifras.server import criar_app

CONFIG = ConfigFirebase("chave", "projeto", "projeto.firebaseapp.com", "app")


def _app(tmp_path, monkeypatch, com_nuvem=True):
    abertos = []
    monkeypatch.setattr("astrocifras.server._abrir_no_navegador", abertos.append)
    banco = Banco(tmp_path / "a.db")
    nuvem = Nuvem(banco, CONFIG, FirebaseFalso()) if com_nuvem else None
    return TestClient(criar_app(banco, lambda *a: None, nuvem=nuvem), base_url="http://127.0.0.1:7788"), abertos, banco


def test_sem_firebase_nao_ha_conta(tmp_path, monkeypatch):
    c, _, _ = _app(tmp_path, monkeypatch, com_nuvem=False)
    assert c.get("/api/conta").json() == {"configurada": False, "entrou": False}
    assert c.post("/api/conta/entrar").status_code == 400


def test_entrar_pelo_navegador(tmp_path, monkeypatch):
    c, abertos, _ = _app(tmp_path, monkeypatch)
    assert c.post("/api/conta/entrar").json() == {"ok": True}
    url = abertos[0]
    assert url.startswith("http://localhost:7788/entrar?estado=")
    estado = url.split("estado=")[1]
    pagina = c.get(f"/entrar?estado={estado}", headers={"host": "localhost:7788"})
    assert pagina.status_code == 200 and "firebase" in pagina.text and '"apiKey": "chave"' in pagina.text
    # Sem o estado certo (outra página tentando pôr a pessoa numa conta que não é a dela): recusado.
    r = c.post("/api/conta/sessao", json={"estado": "outro", "id_token": "tok-1", "refresh_token": "r"})
    assert r.status_code == 400
    r = c.post("/api/conta/sessao", json={"estado": estado, "id_token": "tok-1", "refresh_token": "r"},
               headers={"host": "localhost:7788", "origin": "http://localhost:7788"})
    assert r.status_code == 200
    conta = c.get("/api/conta").json()
    assert conta["entrou"] and conta["email"] == "eu@x.com"
    # O estado vale uma vez.
    assert c.post("/api/conta/sessao", json={"estado": estado, "id_token": "tok-1", "refresh_token": "r"}).status_code == 400
    assert c.post("/api/conta/sair").json() == {"ok": True}
    assert c.get("/api/conta").json()["entrou"] is False


def test_pagina_de_fora_nao_muda_estado(tmp_path, monkeypatch):
    c, _, _ = _app(tmp_path, monkeypatch)
    r = c.post("/api/jobs", json={"url": "https://www.youtube.com/watch?v=abcdefghijk"},
               headers={"origin": "https://site-malicioso.com"})
    assert r.status_code == 403


def test_preferencias(tmp_path, monkeypatch):
    from astrocifras.modelos import Cifra

    c, _, banco = _app(tmp_path, monkeypatch)
    banco.salvar(Cifra(video_id="abcdefghijk", titulo="t", tom="G", bpm=60, linhas=[], url="u"))
    assert c.get("/api/preferencias/abcdefghijk").json() == {"capo": 0, "semitons": 0, "salvo": False}
    assert c.put("/api/preferencias/abcdefghijk", json={"capo": 3, "semitons": -2}).status_code == 200
    assert c.get("/api/preferencias/abcdefghijk").json() == {"capo": 3, "semitons": -2, "salvo": True}
    assert c.put("/api/preferencias/abcdefghijk", json={"capo": 30, "semitons": 0}).status_code == 400
    assert c.put("/api/preferencias/zzzzzzzzzzz", json={"capo": 1, "semitons": 0}).status_code == 404
