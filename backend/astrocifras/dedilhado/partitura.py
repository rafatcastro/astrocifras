"""[13] Saídas do dedilhado: alphaTex (a tela desenha com o alphaTab), MusicXML (MuseScore) e MIDI (conferir de ouvido)."""

from __future__ import annotations

import io
import tempfile
from pathlib import Path

from ..teoria import transpor
from .grade import Base
from .tab import Posicao, por_compasso

# Duração em semicolcheias → código do alphaTex. Sem pontuadas: a nota longa vira nota + pausa.
_VALORES = [(16, 1), (8, 2), (4, 4), (2, 8), (1, 16)]


def _partir(n: int) -> list[int]:
    out = []
    for valor, codigo in _VALORES:
        while n >= valor:
            out.append(codigo)
            n -= valor
    return out


def _texto(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')


def _duracoes(compasso, spc: int):
    """(posições, acorde, semicolcheias que dura) com as pausas (posições None) no meio."""
    out = []
    inicio = compasso[0][0] if compasso else spc
    if inicio > 0:
        out.append((None, None, inicio))
    for k, (slot, pos, acorde) in enumerate(compasso):
        fim = compasso[k + 1][0] if k + 1 < len(compasso) else spc
        out.append((pos, acorde, fim - slot))
    return out


def alphatex(base: Base, tab: list[list[Posicao]], titulo: str, capo: int = 0) -> str:
    spc = base.slots_por_compasso
    linhas = [
        f'\\title "{_texto(titulo)}"',
        f"\\tempo {round(base.bpm) or 80}",
        '\\track "Violão"',
        "\\staff {score tabs}",
        "\\tuning (E4 B3 G3 D3 A2 E2)",
    ]
    if capo:
        linhas.append(f"\\capo {capo}")
    linhas.append(f"\\ts ({base.tempos_por_compasso} 4)")

    compassos = []
    ultimo_acorde = None
    for compasso in por_compasso(base, tab):
        batidas = []
        for pos, acorde, dur in _duracoes(compasso, spc):
            codigos = _partir(dur)
            if pos is None:
                batidas += [f"r.{c}" for c in codigos]
                continue
            notas = " ".join(f"{casa}.{corda}" for corda, casa in pos)
            nota = f"({notas})" if len(pos) > 1 else notas
            primeira = f"{nota}.{codigos[0]}"
            forma = transpor(acorde, -capo) if acorde and acorde != "N" else None
            if forma and forma != ultimo_acorde:
                primeira += f' {{txt "{_texto(forma)}"}}'
                ultimo_acorde = forma
            batidas.append(primeira)
            batidas += [f"r.{c}" for c in codigos[1:]]
        compassos.append(" ".join(batidas))
    return "\n".join(linhas) + "\n" + " |\n".join(compassos) + "\n"


def musicxml(base: Base, tab: list[list[Posicao]], titulo: str, capo: int = 0) -> bytes:
    from music21 import articulations, chord, clef, harmony, metadata, meter, note, stream, tempo

    from .braco import AFINACAO

    spc = base.slots_por_compasso
    parte = stream.Part()
    parte.append(clef.Treble8vbClef())
    parte.append(meter.TimeSignature(f"{base.tempos_por_compasso}/4"))
    parte.append(tempo.MetronomeMark(number=round(base.bpm) or 80))
    anterior = None
    for compasso in por_compasso(base, tab):
        medida = stream.Measure()
        for pos, acorde, dur in _duracoes(compasso, spc):
            ql = dur / 4
            if pos is None:
                medida.append(note.Rest(quarterLength=ql))
                continue
            notas = []
            for corda, casa in pos:
                n = note.Note(AFINACAO[corda] + capo + casa)
                n.articulations += [articulations.StringIndication(corda), articulations.FretIndication(casa)]
                notas.append(n)
            el = chord.Chord(notas, quarterLength=ql) if len(notas) > 1 else notas[0]
            el.quarterLength = ql
            # A cifra vai em cima só onde o acorde muda, como na partitura em alphaTex.
            if acorde and acorde != "N" and acorde != anterior:
                try:
                    medida.append(harmony.ChordSymbol(transpor(acorde, -capo).replace("7M", "maj7")))
                except Exception:
                    pass  # nome que o music21 não entende fica sem cifra em cima, a nota vai igual
            anterior = acorde
            medida.append(el)
        parte.append(medida)
    partitura = stream.Score([parte])
    partitura.metadata = metadata.Metadata(title=titulo)
    with tempfile.TemporaryDirectory() as pasta:
        caminho = Path(pasta) / "dedilhado.musicxml"
        partitura.write("musicxml", fp=str(caminho))
        return caminho.read_bytes()


def midi(base: Base) -> bytes:
    import pretty_midi

    pm = pretty_midi.PrettyMIDI(initial_tempo=base.bpm or 80)
    violao = pretty_midi.Instrument(program=25, name="Violão")  # 25 = violão de aço
    tempos = base.tempos
    for k, e in enumerate(base.eventos):
        inicio = tempos[e.slot] if e.slot < len(tempos) else 0
        prox = base.eventos[k + 1].slot if k + 1 < len(base.eventos) else e.slot + 4
        fim = tempos[min(prox, len(tempos) - 1)] if tempos else inicio + 0.5
        for m in e.notas:
            violao.notes.append(pretty_midi.Note(velocity=80, pitch=m, start=inicio, end=max(fim, inicio + 0.05)))
    pm.instruments.append(violao)
    saida = io.BytesIO()
    pm.write(saida)
    return saida.getvalue()
