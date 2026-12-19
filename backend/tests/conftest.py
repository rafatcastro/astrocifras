import pytest


@pytest.fixture(autouse=True)
def _pasta_de_dados_isolada(tmp_path, monkeypatch):
    # As rotas criam a pasta da música (pasta_job): sem isto, os testes sujariam a pasta de verdade do app.
    monkeypatch.setenv("ASTROCIFRAS_DATA", str(tmp_path / "dados"))
