"""Onde o app guarda o banco e os arquivos de cada música."""

import os
from pathlib import Path


def pasta_dados() -> Path:
    # ASTROCIFRAS_DATA existe para os testes não sujarem a pasta de verdade.
    base = os.environ.get("ASTROCIFRAS_DATA")
    pasta = Path(base) if base else Path.home() / "Library" / "Application Support" / "Astrocifras"
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta


def pasta_job(video_id: str) -> Path:
    pasta = pasta_dados() / "jobs" / video_id
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta
