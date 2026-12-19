# Plano: dedilhado mais fiel ao vídeo

Desenho: `docs/specs/2026-12-19-dedilhado-fidelidade-design.md`.

1. `dedilhado/pulso.py`: `normalizar(tempos, referencia)` e `pulso(rastreador, batidas_cifra, trocas, notas)`;
   testes em `tests/test_pulso.py` (caso real: 0,5 s no começo, 1,0 s depois).
2. `notas.limpar`: re-toque é nota nova; `transcrever` devolve o cru, guardado em `notas-brutas.json`.
3. `grade`: `Evento.fim/forca/arpejo`, `Base.por_tempo` e `versao` 2; grade em fusas com as notas na
   semicolcheia, menos as rápidas (`_pontos`).
4. `partitura`: figuras pontuadas, duração real, `\tempo` por compasso, dinâmica suavizada, arpejo, `sincronia` e
   `andamento`; MusicXML e MIDI nos tempos reais. Testes em `tests/test_partitura.py`; partitura real conferida no
   `AlphaTexImporter` (todos os compassos fecham).
5. Servidor: `/api/dedilhado/{id}/audio?faixa=violao|original`, sincronia e andamento na resposta, base antiga
   refeita sozinha; `tests/conftest.py` isola a pasta de dados.
6. Interface: "Ouvir" (violão do vídeo, vídeo completo, sintetizado) por backing track com sincronia por compasso,
   velocidade de 50% a 125%, "Repetir trecho", faixa de andamento.
