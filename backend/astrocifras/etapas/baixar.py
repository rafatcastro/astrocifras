"""[1] Baixa só o áudio do vídeo."""

from __future__ import annotations

import json
import re
from pathlib import Path

_PADROES = [
    re.compile(r"(?:youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|embed/|live/))([A-Za-z0-9_-]{11})"),
    re.compile(r"youtu\.be/([A-Za-z0-9_-]{11})"),
]


def id_do_video(url: str) -> str | None:
    """O mesmo vídeo colado de jeitos diferentes (youtu.be, &t=, shorts) cai no mesmo id e no mesmo cache."""
    for p in _PADROES:
        m = p.search((url or "").strip())
        if m:
            return m.group(1)
    return None


def baixar(url: str, pasta: Path) -> tuple[Path, str]:
    wav = pasta / "audio.wav"
    meta = pasta / "meta.json"
    if wav.exists() and meta.exists():
        return wav, json.loads(meta.read_text())["titulo"]

    import yt_dlp

    opcoes = {
        "format": "bestaudio/best",
        "outtmpl": str(pasta / "audio.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "wav"}],
    }
    with yt_dlp.YoutubeDL(opcoes) as ydl:
        info = ydl.extract_info(url, download=True)
    titulo = info.get("title") or id_do_video(url) or "Sem título"
    meta.write_text(json.dumps({"titulo": titulo, "duracao": info.get("duration")}, ensure_ascii=False))
    return wav, titulo
