# Astrocifras

App de Mac que recebe o link de um vídeo do YouTube e tira a cifra: letra com os acordes em cima, tom,
± tom, capotraste sugerido, rolagem automática e correção à mão.

Pipeline (Python, `backend/`): yt-dlp → Demucs (voz × instrumental, GPU do Mac) → madmom (acordes, batidas, tom)
→ mlx-whisper (letra com tempo de cada palavra) → alinhador. Interface em React (`web/`), janela em Tauri (`desktop/`),
que sobe o servidor Python do venv deste repositório. Só roda nesta máquina (o `.app` aponta para esta pasta).

```bash
pnpm build                       # testes, interface, .app e instala em /Applications
pnpm test                        # pytest do backend
cd backend && uv run astrocifras <link>   # cifra no terminal
```

Dados em `~/Library/Application Support/Astrocifras`, registro do servidor em `~/Library/Logs/Astrocifras/server.log`.
Precisa de `uv`, `ffmpeg` e `deno` (o yt-dlp usa para o desafio do YouTube), todos do Homebrew.
