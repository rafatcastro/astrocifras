# Dedilhado mais fiel ao vídeo: andamento e detalhes

## Por quê

O dono pediu para "melhorar a questão da velocidade" e "pegar o máximo de detalhes na forma como é tocado no
vídeo". Medido em "Linda Demais" (pTfhdeUNaIk):

- **Andamento:** o rastreador de tempos fortes contou batidas de 0,5 s no primeiro minuto e de 1,0 s no resto (o
  dobro e o tempo certo). A grade mudava de nível no meio da música, os compassos do começo tinham metade da
  duração e a partitura tinha um `\tempo` só (86), que não batia com nenhum trecho: o player andava em outra
  velocidade que o vídeo.
- **Notas perdidas:** o `limpar` juntava toda nota que começava antes de a mesma nota anterior terminar (a corda
  tocada de novo enquanto soava). Saíam 252 das 751 notas; o recall dos ataques do áudio caía de 0,83 para 0,71.
  Os limiares do basic-pitch já estão no melhor ponto (mais baixos: +3 pontos de recall, −8 de precisão).
- **Expressão:** sem duração real (toda nota durava até a próxima), sem pontuadas, sem dinâmica, sem arpejo.

## O que muda

1. **Pulso de um nível só** (`dedilhado/pulso.py`): o nível de referência é o das batidas da cifra
   (`ritmo.json`, que se mantém num nível), metade dele se as notas pedirem mais que semicolcheias. As batidas do
   rastreador de tempos fortes são normalizadas: batida a mais (metade do intervalo) sai, falta (dobro) ganha a do
   meio. Compasso (3 ou 4) e fase do tempo forte por votos: tempos fortes do rastreador onde ele estava no nível
   certo, trocas de acorde e baixos.
2. **Andamento por compasso:** `\tempo` no compasso que muda mais de 3%; MusicXML com a marca de metrônomo; MIDI
   nos tempos reais.
3. **Tocar com o áudio do vídeo** (backing track do alphaTab 1.9): "Ouvir: violão do vídeo | vídeo completo |
   partitura sintetizada", com um ponto de sincronia por compasso (o instante real do tempo forte). O cursor anda
   na partitura com o som de verdade. Velocidade de 50% a 125%, e "Repetir trecho" (arrastar sobre a partitura
   escolhe o trecho).
4. **Notas:** re-tocar a mesma nota é nota nova; só junta o que o basic-pitch partiu com intervalo de até 40 ms.
   O cache passa a guardar a saída crua do basic-pitch (`notas-brutas.json`), para mudar a limpeza sem
   transcrever de novo.
5. **Detalhes na partitura:** duração real (nota curta seguida de pausa), figuras pontuadas, dinâmica por compasso
   (p, mp, mf, f pelos quantis da força da própria música) e arpejo (3+ notas espalhadas por 30 ms ou mais: do
   grave ao agudo é `bd`, o contrário `bu`).
6. **Dedilhado antigo** (base sem `versao` 2) é refeito sozinho ao abrir a aba.

## Fora

Ligados (hammer-on/pull-off), tercinas (medido: não melhoram o encaixe aqui), editor de nota.
