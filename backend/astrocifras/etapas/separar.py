"""[2] Separa a voz do instrumental com o Demucs."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def separar(wav: Path, pasta: Path) -> tuple[Path, Path]:
    saida = pasta / "htdemucs" / wav.stem
    voz, instrumental = saida / "vocals.wav", saida / "no_vocals.wav"
    if voz.exists() and instrumental.exists():
        return voz, instrumental

    # Em processo à parte: o PyTorch não devolve a memória da GPU ao servidor, que fica aberto horas.
    # A GPU do Mac (mps) primeiro; se alguma operação não existir lá, a CPU.
    erro = ""
    for device in ("mps", "cpu"):
        r = subprocess.run(
            [sys.executable, "-m", "demucs", "--two-stems=vocals", "-n", "htdemucs",
             "-d", device, "-o", str(pasta), str(wav)],
            capture_output=True, text=True,
        )
        if r.returncode == 0 and voz.exists():
            return voz, instrumental
        erro = (r.stderr or r.stdout)[-800:]
    raise RuntimeError(f"O Demucs não conseguiu separar a voz: {erro}")
