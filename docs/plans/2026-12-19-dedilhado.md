# Dedilhado Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** partitura + tab + padrão P-I-M-A do violão do vídeo. **Spec:** `docs/specs/2026-12-19-dedilhado-design.md`

**Tech:** basic-pitch 0.4 (CoreML), madmom downbeats, music21, pretty_midi, @coderline/alphatab 1.9 + alphatab-vite.

## Global Constraints
- Python 3.11; setuptools<81 (resampy importa pkg_resources). Afinação padrão E2 A2 D3 G3 B3 E4; cordas 1 (mi agudo) a 6.
- Grade de semicolcheias; compasso 3 ou 4 tempos. Tab: uma nota por corda por evento, abertura ≤ 4 casas, casa ≤ 15.

## Review Focus
- Música sem violão/sem notas → dedilhado "vazio" com mensagem, não erro (Task 3).
- Nota abaixo do alcance com capo (grave demais) → sobe uma oitava em vez de sumir ou quebrar (Task 2).
- Mais de 6 notas no mesmo ponto → fica com as 6 mais fortes (Task 1).
- Música antiga sem os wavs no cache → baixa/separa de novo antes do dedilhado (Task 3).
- alphaTex com título com aspas → escapado (Task 2).

### Task 1: notas e grade — `dedilhado/notas.py`, `grade.py`, testes `test_grade.py`
- `limpar(notas: list[tuple[ini,fim,midi,conf]]) -> list[Nota]`; `grade(batidas: list[float], tempos_por_compasso) -> list[float]` (16 por compasso de 4);
  `quantizar(notas, grade, acordes: list[SegmentoAcorde], tempos_por_compasso) -> Base` (`eventos: [{slot, notas, acorde}]`, `slots_por_compasso`, `bpm`).
### Task 2: braço, tab, padrão, partitura — `braco.py`, `tab.py`, `padrao.py`, `partitura.py`, testes
- `posicoes(midi, capo) -> list[(corda, casa)]`; `molde(acorde) -> dict[corda, casa]`; `tablatura(base, capo) -> list[list[(corda,casa)]]`;
  arpejo de D (D3 A3 D4 F#4) sai `0.4 2.3 3.2 2.1`; `padroes(base, tab) -> list[Padrao]`; `alphatex(...) -> str`; `musicxml(...) -> bytes`; `midi(...) -> bytes`.
### Task 3: pipeline + API — `dedilhado/__init__.py` (`gerar(video_id, url, avisar) -> Base`), `banco.py` tabela `dedilhados`, fila com etapa "dedilhado", rotas
### Task 4: interface — abas, padrões, alphaTab (player, velocidade, imprimir), exportar; build e instalar
