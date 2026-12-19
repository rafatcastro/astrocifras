# Astrocifras Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** App de Mac (Tauri) que recebe um link do YouTube e devolve a cifra (letra + acordes, tom, ± tom, capotraste).

**Architecture:** Backend Python (FastAPI, pipeline yt-dlp → Demucs → madmom → mlx-whisper → alinhador) rodado por `uv`;
interface React dentro do Tauri, que sobe o backend como processo filho e navega até a URL que ele imprime.

**Tech Stack:** Python 3.11 + uv, FastAPI, demucs, madmom (git), mlx-whisper, pytest; React 18 + Vite + Tailwind 3 + TypeScript; Tauri 2.

**Spec:** `docs/specs/2026-12-19-tirador-de-cifras-design.md`

## Global Constraints

- Só este Mac (arm64). Python 3.11 fixado em `backend/.python-version`.
- Dados em `~/Library/Application Support/Astrocifras/` (`app.db`, `jobs/<video_id>/`); `ASTROCIFRAS_DATA` sobrescreve.
- Servidor só em `127.0.0.1`, porta livre; imprime `ASTROCIFRAS_URL=<url>` no stdout.
- Código e comentários em português; comentários explicam o porquê.
- Transposição na interface; o backend guarda a cifra no tom original.

## Review Focus

- Link inválido / vídeo privado / sem rede → job em `erro` com mensagem legível, sem derrubar o servidor (teste em Task 5).
- Música instrumental (Whisper sem palavras) → cifra só com linhas de acordes (teste em Task 3).
- Acorde `N` (sem acorde) e rótulos estranhos (`A:min7`, `C#:maj/5`) → parse não quebra (teste em Task 2).
- Mesmo vídeo colado duas vezes (com `&t=`, `youtu.be`, `shorts/`) → reusa o mesmo `video_id` (teste em Task 5).
- Backend demorando a subir na primeira vez (instalando deps) → a janela mostra carregando, sem timeout curto (Task 7).

---

### Task 1: Esqueleto do backend + ambiente

**Files:** `backend/pyproject.toml`, `backend/.python-version`, `backend/astrocifras/__init__.py`, `backend/astrocifras/config.py`, `.gitignore`

- [ ] `uv init` com deps: `yt-dlp demucs mlx-whisper fastapi uvicorn numpy<2 scipy soundfile librosa cython`, `madmom @ git+https://github.com/CPJKU/madmom`; dev: `pytest httpx`. Scripts: `astrocifras = astrocifras.cli:main`, `astrocifras-server = astrocifras.server:main`.
- [ ] `config.py`: `pasta_dados() -> Path`, `pasta_job(video_id) -> Path`.
- [ ] `uv sync` passa e `uv run python -c "import madmom, demucs, mlx_whisper"` funciona. Commit.

### Task 2: Teoria musical

**Files:** `backend/astrocifras/teoria.py`, `backend/tests/test_teoria.py`

**Produces:** `normalizar(rotulo: str) -> str` (`"A:min"→"Am"`, `"C:maj"→"C"`, `"N"→"N"`, `"A:min7"→"Am7"`, `"C#:maj/5"→"C#"`),
`transpor(acorde: str, semitons: int, bemois: bool=False) -> str` (`"D",2→"E"`, `"A/C#",1→"Bb/D"` com bemóis),
`usa_bemois(tom: str) -> bool`, `sugerir_capo(acordes: list[str]) -> tuple[int, int]` (capo, semitons p/ forma).

- [ ] Testes com os valores acima + `sugerir_capo(["D","A","Bm","G"]) == (2, -2)` (forma de C: C G Am F). Implementar. Passar. Commit.

### Task 3: Alinhador e formatador

**Files:** `backend/astrocifras/modelos.py`, `backend/astrocifras/alinhar.py`, `backend/tests/test_alinhar.py`

**Produces:** dataclasses `SegmentoAcorde(inicio, fim, rotulo)`, `Palavra(texto, inicio, fim)`, `Linha(texto: str, acordes: list[tuple[int,str]], secao: str|None)`, `Cifra(video_id, titulo, tom, bpm, linhas)` com `to_dict()/from_dict()`;
`limpar(segs, minimo=0.4) -> list[SegmentoAcorde]`, `quantizar(segs, batidas: list[float]) -> list`,
`montar_linhas(palavras, segs, pausa=0.8) -> list[Linha]`, `cifra_em_texto(cifra) -> str`.

- [ ] Testes: vizinhos iguais se juntam, < 0,4 s some; troca a 2.13 s com batidas [2.0, 2.5] vai para 2.0; acorde marcado no caractere da palavra que toca; intro sem voz vira `Linha(texto="", acordes=..., secao="Intro")`; sem palavras → só linhas de acordes. Implementar. Passar. Commit.

### Task 4: Etapas do pipeline

**Files:** `backend/astrocifras/etapas/{baixar,separar,acordes,letra,ritmo,tom}.py`, `backend/astrocifras/pipeline.py`, `backend/astrocifras/cli.py`

**Produces:** `id_do_video(url) -> str|None`; `baixar(url, pasta) -> (wav, titulo)`; `separar(wav, pasta) -> (voz, instrumental)`;
`acordes(wav) -> list[SegmentoAcorde]`; `letra(voz) -> list[Palavra]`; `batidas(wav) -> (list[float], bpm)`; `tom(wav) -> str`;
`rodar(url, avisar: Callable[[str], None]) -> Cifra` (pula a etapa cujo arquivo já existe na pasta do job).

- [ ] Teste de `id_do_video` (watch?v=, youtu.be, shorts, &t=, inválido → None). Implementar cada etapa. CLI imprime `cifra_em_texto`.
- [ ] Rodar a CLI numa música real e conferir a saída. Commit.

### Task 5: Servidor

**Files:** `backend/astrocifras/{banco,fila,server}.py`, `backend/tests/test_server.py`

- [ ] SQLite `cifras(video_id PK, titulo, url, dados JSON, criado_em, editado_em)`; fila de um trabalhador (thread) com jobs em memória.
- [ ] Rotas do spec. Testes com o pipeline trocado por falso: POST cria job e GET chega a `pronto`; mesmo vídeo devolve a cifra pronta; pipeline que lança vira `erro` com mensagem; link inválido → 400. Servir `web/dist` estático quando existir. Commit.

### Task 6: Interface

**Files:** `web/` (Vite React TS + Tailwind): `src/api.ts`, `src/App.tsx`, `src/components/{Historico,EntradaLink,Progresso,VisaoCifra}.tsx`, `src/teoria.ts`

- [ ] `teoria.ts` espelha `transpor`/`sugerir_capo`. Tela do spec: histórico, link, progresso por etapa, cifra monoespaçada com ± tom, capo, rolagem automática, edição da letra (salva via PUT). `pnpm build` passa. Commit.

### Task 7: Tauri

**Files:** `desktop/src-tauri/{Cargo.toml,tauri.conf.json,src/lib.rs,src/main.rs}`, `desktop/carregando/index.html`, `package.json` raiz com `build`

- [ ] `lib.rs` roda `uv run --project <BACKEND> astrocifras-server`, lê stdout até `ASTROCIFRAS_URL=`, navega; sem timeout duro (mostra "preparando"); mata o filho ao sair.
- [ ] `pnpm build` gera o `.app`; instalar em /Applications e abrir. Commit.
