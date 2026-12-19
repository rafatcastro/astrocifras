# Dedilhado — desenho

## Intenção

Além da cifra, o app mostra **como o violonista do vídeo dedilha**: partitura + tablatura do violão, com o padrão
da mão direita (P-I-M-A) de cada trecho, para quem quer tocar o cover igual. Arquitetura de referência: a seção 6.1
do documento "Tirador de Cifras — Arquitetura" (ramo [9]–[13]).

## Metas / não-metas

- **Metas:** padrões de dedilhado nomeados ("Padrão A: P-I-M-A-M-I") e em que compassos aparecem; partitura + tab
  renderizadas no app com os nomes dos acordes, tocando junto (sintetizador) com cursor e velocidade ajustável;
  tab que respeita o capotraste escolhido na cifra; exportar MusicXML e MIDI; imprimir.
- **Não-metas agora:** editor de nota (clicar e trocar corda/casa), separação `htdemucs_6s`, PDF pelo MuseScore
  (não instalado nesta máquina; a impressão do próprio alphaTab substitui), tocar o áudio original sincronizado.

## Decisões (minhas, com o porquê)

- **Áudio de entrada:** o `no_vocals.wav` que a cifra já gera (`--two-stems=vocals`). O próprio documento diz que em
  cover voz + violão ele é mais limpo que a faixa de violão do modelo de 6 faixas, e não custa outra separação.
- **Quando roda:** automaticamente depois da cifra, na mesma fila, como etapa "dedilhado". A cifra é salva antes e já
  abre; o dedilhado chega em seguida. Músicas antigas ganham o botão "Tirar o dedilhado".
- **O que fica guardado:** só a base (notas quantizadas na grade de semicolcheias, acorde de cada momento, compasso,
  andamento), numa tabela `dedilhados`. A tab, os padrões e o alphaTex são calculados a cada pedido, com o capo da
  vez (`?capo=N`): é rápido e o capo muda na tela.
- **Tom:** o dedilhado fica no tom da gravação; o ± tom vale só para a cifra (transpor dedilhado muda a digitação toda).

## Como fica

Backend `backend/astrocifras/dedilhado/`:
- `notas.py` [9] basic-pitch → notas; limpa: MIDI 40–88, confiança ≥ 0,35, ≥ 50 ms, junta repetidas coladas.
- `ritmo` [10] madmom downbeats (3 ou 4 tempos) → grade de semicolcheias; `grade.py` puxa cada nota para o ponto
  mais perto; notas no mesmo ponto formam um evento; cada evento leva o acorde daquele instante.
- `braco.py` afinação padrão, casas de cada nota, moldes de acorde (os mesmos dos diagramas da tela).
- `tab.py` [11] Viterbi por evento: candidatos = atribuições de corda/casa (uma nota por corda, abertura ≤ 4 casas);
  custo = fora do molde do acorde + salto de região + casa alta. Com capo, as casas contam a partir dele.
- `padrao.py` [12] cada compasso vira um conjunto (semicolcheia, dedo) com P nas cordas 6/5/4, I na 3, M na 2,
  A na 1; compassos parecidos (Jaccard ≥ 0,6) se agrupam; grupos com 2+ compassos viram Padrão A, B…
- `partitura.py` [13] alphaTex (`\staff {score tabs}`, `\capo`, `\ts`, nomes dos acordes com `{txt}`),
  MusicXML (music21) e MIDI (pretty_midi).

API: `GET /api/dedilhado/{id}?capo=N` (JSON: estado, padrões, compassos, alphaTex), `POST /api/dedilhado/{id}`
(gera para música antiga), `GET /api/dedilhado/{id}.musicxml|.mid` (salva em ~/Downloads e mostra no Finder).

Interface: abas **Cifra | Dedilhado** na página da música. Dedilhado: padrões no topo (dedos P-I-M-A e
compassos), depois partitura + tab (alphaTab) com Tocar/Pausar, velocidade, Imprimir, MusicXML, MIDI.
