# Astrocifras — desenho

## Intenção

App de Mac em que o dono cola o link de um vídeo do YouTube (um cover, por exemplo "Linda Demais") e recebe a
cifra pronta, no estilo do Cifra Club: letra com os acordes em cima, tom, transposição e sugestão de
capotraste. Serve para tocar junto e revisar de ouvido; não precisa acertar 100%.

## Metas, não-metas, anti-metas

- **Metas:** colar link → cifra em poucos minutos no M5; ± tom; capotraste sugerido; letra editável; histórico
  (o mesmo vídeo abre na hora, sem reprocessar).
- **Não-metas (agora):** distribuir para outras pessoas, instalador assinado, Windows/Linux, upload de áudio,
  detecção de refrão, votação entre modelos de acorde.
- **Anti-metas:** depender de serviço na nuvem; app que trava a janela enquanto processa; precisar de terminal
  para usar depois de instalado.

## Restrições

- Só este Mac (Apple Silicon, M5, 16 GB). Ferramentas já presentes: `uv`, `ffmpeg`, `yt-dlp`, Rust, pnpm.
- Baixar áudio do YouTube é uso pessoal (termos do YouTube).

## Abordagens consideradas

1. **Tauri + sidecar Python gerenciado pelo `uv` (escolhida).** A janela sobe `uv run` num backend FastAPI que
   imprime a URL (o mesmo esquema do Astroflix: `ASTROCIFRAS_URL=`). O ambiente Python fica num venv do projeto;
   o primeiro uso o cria. Simples e rápido de iterar, funciona só nesta máquina.
2. **Python embutido no app (PyInstaller/python-build-standalone + torch).** Distribuível, mas 1–2 GB, assinatura
   e notarização. Descartado: não é para distribuir.
3. **Tudo nativo (whisper.cpp, demucs.cpp, acordes em Rust).** Leve, mas reescreve o reconhecimento de acordes.
   Descartado: custo alto e menos preciso.

## Como fica

### Pipeline (backend Python, `backend/astrocifras/`)

`download` (yt-dlp, só áudio, wav) → `separate` (Demucs `htdemucs`, `--two-stems=vocals`, MPS) → `chords`
(madmom CNN+CRF; Chordino como alternativa atrás da mesma interface) → `lyrics` (`mlx-whisper`, palavras com tempo,
`language="pt"`) → `rhythm` (batidas do madmom) → `key` (tom pelo madmom) → `align` → `format`.

Cada etapa é uma função que recebe arquivo/estrutura e devolve outra; os intermediários ficam em
`~/Library/Application Support/Astrocifras/jobs/<video_id>/` para reaproveitar.

### Alinhador (como no documento de arquitetura)

Junta acordes iguais vizinhos, descarta < 0,4 s, puxa cada troca para a batida mais próxima, quebra a letra em
linhas com pausa > 0,8 s, marca o acorde no caractere da palavra que toca naquele instante, e trechos sem voz
viram linhas só de acordes (`[Intro] D  A  Bm  G`).

### Teoria

Parse de rótulos (`A:min` → `Am`, `N` = sem acorde), transposição por semitons com sustenidos/bemóis conforme o
tom, capotraste: testa as 12 transposições e escolhe a com mais acordes fáceis (C, G, D, A, E, Am, Em, Dm).
A transposição é feita **na interface** (instantânea); o backend guarda a cifra no tom original.

### API (FastAPI, 127.0.0.1, porta livre)

- `POST /api/jobs {url}` → `{job_id, video_id}`; se o vídeo já está pronto, devolve direto.
- `GET /api/jobs/{id}` → etapa (`baixando`, `separando`, `acordes`, `letra`, `alinhando`, `pronto`, `erro`) e mensagem.
- `GET /api/cifras` → histórico. `GET /api/cifras/{video_id}` → cifra (JSON estruturado).
- `PUT /api/cifras/{video_id}` → salva edições da letra/acordes.
- `DELETE /api/cifras/{video_id}`.

Um job por vez, numa thread de trabalho; os outros esperam na fila em memória. Cache/histórico em SQLite
(`app.db` na pasta de dados).

### Interface (React + Vite + Tailwind, dentro do Tauri)

```
┌ Histórico ─────┬──────────────────────────────────────────────┐
│ Linda Demais   │ [ cole o link do YouTube ...      ] [Tirar]  │
│ Outra música   │                                              │
│                │ Linda Demais — cover          Tom: D         │
│                │ [-] tom [+]   capo 2 → forma de C   [▶ rolar]│
│                │                                              │
│                │ [Intro] D  A/C#  Bm  G                       │
│                │ D              A                             │
│                │   Primeira linha da letra aqui               │
└────────────────┴──────────────────────────────────────────────┘
```

Fonte monoespaçada na cifra, acordes em destaque, progresso por etapa enquanto processa, edição da letra no lugar,
rolagem automática com velocidade ajustável.

### Desktop (Tauri 2, `desktop/`)

Ao abrir, roda `uv run --project <backend> astrocifras-server`; lê o stdout até `ASTROCIFRAS_URL=` e navega a
janela; mata o processo ao sair. O caminho do backend é embutido no build (só esta máquina). Tela de carregamento
enquanto o Python sobe (a primeira vez instala as dependências e baixa os modelos, alguns minutos).

## Ordem

1. Backend + CLI (`astrocifras <link>`) com acordes e tom; 2. letra, batidas, alinhador, cifra em texto;
3. API; 4. interface + Tauri; 5. build do `.app` instalado em /Applications.

## Deixado para quem constrói

Versões exatas das dependências (fixadas no `uv.lock`), modelo do Whisper (começar com `large-v3-turbo` do MLX
e cair para `small` se for lento), limiares do alinhador (ajustar com músicas reais).
