"""Desenha o ícone (diagrama de acorde de G em caneta azul) em PNG 1024, sem dependências."""
import struct, sys, zlib

N = 1024
FUNDO, PAPEL, TINTA = (0x2B, 0x45, 0xC4), (0xF4, 0xF6, 0xF2), (0x18, 0x21, 0x1D)
px = [[None] * N for _ in range(N)]

def dentro_arredondado(x, y, x0, y0, x1, y1, r):
    if not (x0 <= x < x1 and y0 <= y < y1): return False
    cx = min(max(x, x0 + r), x1 - r - 1); cy = min(max(y, y0 + r), y1 - r - 1)
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r

cordas = [312 + i * 80 for i in range(6)]          # 6 cordas
trastes = [300 + i * 130 for i in range(5)]        # pestana + 4 casas
bolas = [(0, 2), (1, 1), (5, 2)]                   # G: 6ª casa 3, 5ª casa 2, 1ª casa 3 (corda, casa)
bolas = [(cordas[c], trastes[f] + 65) for c, f in [(0, 2), (1, 1), (5, 2)]]
for y in range(N):
    for x in range(N):
        cor = None
        if dentro_arredondado(x, y, 80, 80, 944, 944, 190): cor = FUNDO
        if dentro_arredondado(x, y, 232, 220, 792, 860, 60): cor = PAPEL
        if cor == PAPEL:
            if 300 <= y <= trastes[-1] and any(abs(x - c) <= 5 for c in cordas): cor = TINTA
            if cordas[0] - 5 <= x <= cordas[-1] + 5:
                if any(abs(y - t) <= (14 if i == 0 else 5) for i, t in enumerate(trastes)): cor = TINTA
            if any((x - bx) ** 2 + (y - by) ** 2 <= 34 ** 2 for bx, by in bolas): cor = FUNDO
        px[y][x] = cor

raw = b"".join(b"\x00" + b"".join(bytes(c + (255,)) if c else b"\x00\x00\x00\x00" for c in linha) for linha in px)
def chunk(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", N, N, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
open(sys.argv[1], "wb").write(png)
