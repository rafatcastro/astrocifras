"""[4] Letra com o tempo de cada palavra (Whisper na GPU do Mac, pelo MLX)."""

from __future__ import annotations

from pathlib import Path

from ..modelos import Palavra

MODELO = "mlx-community/whisper-large-v3-turbo"


def letra(voz: Path, idioma: str | None = "pt") -> list[Palavra]:
    import mlx_whisper

    r = mlx_whisper.transcribe(
        str(voz),
        path_or_hf_repo=MODELO,
        language=idioma,
        word_timestamps=True,
        # Sem o texto anterior como contexto: em música, o Whisper entra em laço repetindo o refrão.
        condition_on_previous_text=False,
        verbose=None,
    )
    palavras = []
    for seg in r.get("segments", []):
        # Trecho que o Whisper acha que é silêncio costuma ser alucinação ("Legendas por...").
        if seg.get("no_speech_prob", 0) > 0.6:
            continue
        for w in seg.get("words", []):
            texto = w["word"].strip()
            if texto:
                palavras.append(Palavra(texto, float(w["start"]), float(w["end"])))
    return palavras
