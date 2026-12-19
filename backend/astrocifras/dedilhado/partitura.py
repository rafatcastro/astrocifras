"""[13] Saídas do dedilhado: alphaTex (a tela desenha com o alphaTab), MusicXML (MuseScore) e MIDI (conferir de ouvido).

Tudo segue o vídeo: andamento por compasso (o rubato de quem toca), duração real de cada nota, dinâmica e arpejo.
"""

from __future__ import annotations

import io
import tempfile
from pathlib import Path
from statistics import median

from ..teoria import transpor
from .grade import Base, Evento
from .tab import Posicao, compassos_tocados

# Duração em fusas → (código do alphaTex, pontuada). As pontuadas cobrem o "soa três semicolcheias" do dedilhado.
_FIGURAS = [(32, 1, False), (24, 2, True), (16, 2, False), (12, 4, True), (8, 4, False),
            (6, 8, True), (4, 8, False), (3, 16, True), (2, 16, False), (1, 32, False)]
MUDA_ANDAMENTO = 0.03  # o compasso ganha \tempo só se mudar mais que isso: rubato pequeno não enche a partitura
_NIVEIS = ["p", "mp", "mf", "f"]


def _partir(fusas: int) -> list[tuple[int, bool]]:
    out = []
    for valor, codigo, ponto in _FIGURAS:
        while fusas >= valor:
            out.append((codigo, ponto))
            fusas -= valor
    return out


def _texto(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')


def _figuras(base: Base, compasso: list[tuple[int, list[Posicao], Evento]]):
    """(posições ou None para pausa, evento, [(código, pontuada)]) do compasso, em ordem.

    A nota soa até o fim dela (evento.fim) ou até a próxima, o que vier antes; o resto até a próxima é pausa.
    Sobra de menos de uma semicolcheia não vira pausa: a nota a absorve (fusa de silêncio é ruído da medição).
    """
    spc = base.slots_por_compasso
    fator = max(1, 8 // base.por_tempo)  # pontos da grade → fusas
    semi = max(1, base.por_tempo // 4)
    out = []
    inicio = compasso[0][0] if compasso else spc
    if inicio > 0:
        out.append((None, None, _partir(inicio * fator)))
    for k, (slot, pos, e) in enumerate(compasso):
        proximo = compasso[k + 1][0] if k + 1 < len(compasso) else spc
        espaco = proximo - slot
        soa = espaco
        if e.fim > e.slot:
            soa = min(espaco, max(1, e.fim - e.slot))
        if espaco - soa < semi:
            soa = espaco
        figuras = _partir(soa * fator)
        out.append((pos, e, figuras[:1]))
        resto = figuras[1:] + _partir((espaco - soa) * fator)
        if resto:
            out.append((None, None, resto))
    return out


def _andamentos(base: Base, indices: list[int]) -> list[float]:
    """O bpm de cada compasso pelo instante real dos tempos fortes; sem os tempos, o bpm médio."""
    spc = base.slots_por_compasso
    out: list[float] = []
    for b in indices:
        a, z = b * spc, (b + 1) * spc
        if z < len(base.tempos) and base.tempos[z] > base.tempos[a]:
            out.append(60.0 * base.tempos_por_compasso / (base.tempos[z] - base.tempos[a]))
        else:
            out.append(out[-1] if out else (base.bpm or 80.0))
    return out


def _dinamicas(base: Base, compassos) -> list[str | None]:
    """p, mp, mf ou f por compasso, pela força relativa à da própria música (cada gravação tem seu volume)."""
    forcas = sorted(e.forca for e in base.eventos)
    if not forcas:
        return [None] * len(compassos)
    fraco, forte = forcas[int(len(forcas) * 0.1)], forcas[min(len(forcas) - 1, int(len(forcas) * 0.9))]
    if forte - fraco < 0.05:
        return [None] * len(compassos)  # sem variação (ou base antiga, sem força): não inventa dinâmica
    relativas = [
        (median(e.forca for _, _, e in c) - fraco) / (forte - fraco) if c else None for _, c in compassos
    ]
    # Média de 4 compassos e histerese: a força de um compasso sozinho oscila com as notas que ele tem, e
    # trocar a dinâmica a cada compasso é ruído, não expressão.
    out: list[str | None] = []
    nivel = None
    for i, r in enumerate(relativas):
        if r is None:
            out.append(None)
            continue
        janela = [x for x in relativas[max(0, i - 1): i + 3] if x is not None]
        media = sum(janela) / len(janela)
        alvo = min(3, max(0, int(media * 4)))
        if nivel is None or abs(media - (nivel + 0.5) / 4) > 0.2:
            nivel = alvo
        out.append(_NIVEIS[nivel])
    return out


def sincronia(base: Base, tab: list[list[Posicao]]) -> list[dict]:
    """O instante do vídeo (ms) em que cada compasso da partitura começa: o player acompanha o áudio original."""
    spc = base.slots_por_compasso
    out = []
    for i, (b, _) in enumerate(compassos_tocados(base, tab)):
        if (b + 1) * spc >= len(base.tempos):
            break
        inicio, fim = base.tempos[b * spc], base.tempos[(b + 1) * spc]
        if fim <= 0:
            continue
        if inicio < 0:
            # A anacruse começa antes do vídeo: o ponto vai para onde, dentro do compasso, o vídeo começa.
            out.append({"compasso": i, "posicao": round(-inicio / (fim - inicio), 4), "ms": 0})
        else:
            out.append({"compasso": i, "posicao": 0.0, "ms": round(inicio * 1000)})
    return out


def andamento(base: Base, tab: list[list[Posicao]]) -> dict:
    """O bpm típico e a faixa em que ele anda (sem os 10% das pontas, que são ritardando e erro de medida)."""
    bpms = sorted(_andamentos(base, [b for b, _ in compassos_tocados(base, tab)]))
    if not bpms:
        return {"medio": round(base.bpm), "min": round(base.bpm), "max": round(base.bpm)}
    corte = len(bpms) // 10
    return {"medio": round(median(bpms)), "min": round(bpms[corte]), "max": round(bpms[-1 - corte])}


def alphatex(base: Base, tab: list[list[Posicao]], titulo: str, capo: int = 0) -> str:
    compassos = compassos_tocados(base, tab)
    bpms = _andamentos(base, [b for b, _ in compassos])
    dinamicas = _dinamicas(base, compassos)
    linhas = [
        f'\\title "{_texto(titulo)}"',
        f"\\tempo {round(bpms[0]) if bpms else round(base.bpm) or 80}",
        '\\track "Violão"',
        "\\staff {score tabs}",
        "\\tuning (E4 B3 G3 D3 A2 E2)",
    ]
    if capo:
        linhas.append(f"\\capo {capo}")
    linhas.append(f"\\ts ({base.tempos_por_compasso} 4)")

    saida = []
    ultimo_acorde = None
    ultimo_bpm = round(bpms[0]) if bpms else 0
    ultima_dinamica = None
    for i, (_, compasso) in enumerate(compassos):
        batidas = []
        bpm = round(bpms[i])
        if i > 0 and abs(bpm - ultimo_bpm) > ultimo_bpm * MUDA_ANDAMENTO:
            batidas.append(f"\\tempo {bpm}")
            ultimo_bpm = bpm
        dinamica = dinamicas[i]
        for pos, e, figuras in _figuras(base, compasso):
            for k, (codigo, ponto) in enumerate(figuras):
                if pos is None or k > 0:
                    batidas.append(f"r.{codigo}" + (" {d}" if ponto else ""))
                    continue
                efeitos = ["d"] if ponto else []
                if e.arpejo:
                    efeitos.append("bd" if e.arpejo == "d" else "bu")
                if dinamica and dinamica != ultima_dinamica:
                    efeitos.append(f"dy {dinamica}")
                    ultima_dinamica = dinamica
                forma = transpor(e.acorde, -capo) if e.acorde and e.acorde != "N" else None
                if forma and forma != ultimo_acorde:
                    efeitos.append(f'txt "{_texto(forma)}"')
                    ultimo_acorde = forma
                notas = " ".join(f"{casa}.{corda}" for corda, casa in pos)
                nota = f"({notas})" if len(pos) > 1 else notas
                batidas.append(f"{nota}.{codigo}" + (f" {{{' '.join(efeitos)}}}" if efeitos else ""))
        saida.append(" ".join(batidas))
    return "\n".join(linhas) + "\n" + " |\n".join(saida) + "\n"


def musicxml(base: Base, tab: list[list[Posicao]], titulo: str, capo: int = 0) -> bytes:
    from music21 import articulations, chord, clef, dynamics, expressions, harmony, metadata, meter, note, stream, tempo

    from .braco import AFINACAO

    compassos = compassos_tocados(base, tab)
    bpms = _andamentos(base, [b for b, _ in compassos])
    niveis = _dinamicas(base, compassos)
    parte = stream.Part()
    parte.append(clef.Treble8vbClef())
    parte.append(meter.TimeSignature(f"{base.tempos_por_compasso}/4"))
    anterior = None
    ultimo_bpm = None
    ultima_dinamica = None
    for i, (_, compasso) in enumerate(compassos):
        medida = stream.Measure()
        bpm = round(bpms[i])
        if ultimo_bpm is None or abs(bpm - ultimo_bpm) > ultimo_bpm * MUDA_ANDAMENTO:
            medida.append(tempo.MetronomeMark(number=bpm))
            ultimo_bpm = bpm
        if niveis[i] and niveis[i] != ultima_dinamica:
            medida.append(dynamics.Dynamic(niveis[i]))
            ultima_dinamica = niveis[i]
        for pos, e, figuras in _figuras(base, compasso):
            for k, (codigo, ponto) in enumerate(figuras):
                ql = 4 / codigo * (1.5 if ponto else 1)
                if pos is None or k > 0:
                    medida.append(note.Rest(quarterLength=ql))
                    continue
                notas = []
                for corda, casa in pos:
                    n = note.Note(AFINACAO[corda] + capo + casa)
                    n.articulations += [articulations.StringIndication(corda), articulations.FretIndication(casa)]
                    notas.append(n)
                el = chord.Chord(notas, quarterLength=ql) if len(notas) > 1 else notas[0]
                el.quarterLength = ql
                if e.arpejo and len(notas) > 1:
                    el.expressions.append(expressions.ArpeggioMark("up" if e.arpejo == "d" else "down"))
                # A cifra vai em cima só onde o acorde muda, como na partitura em alphaTex.
                if e.acorde and e.acorde != "N" and e.acorde != anterior:
                    try:
                        medida.append(harmony.ChordSymbol(transpor(e.acorde, -capo).replace("7M", "maj7")))
                    except Exception:
                        pass  # nome que o music21 não entende fica sem cifra em cima, a nota vai igual
                anterior = e.acorde
                medida.append(el)
        parte.append(medida)
    partitura = stream.Score([parte])
    partitura.metadata = metadata.Metadata(title=titulo)
    with tempfile.TemporaryDirectory() as pasta:
        caminho = Path(pasta) / "dedilhado.musicxml"
        partitura.write("musicxml", fp=str(caminho))
        return caminho.read_bytes()


def midi(base: Base) -> bytes:
    """As notas nos instantes reais do vídeo (a grade segue o rubato), com a força e o arpejo de quem toca."""
    import pretty_midi

    pm = pretty_midi.PrettyMIDI(initial_tempo=base.bpm or 80)
    violao = pretty_midi.Instrument(program=25, name="Violão")  # 25 = violão de aço
    tempos = base.tempos
    passo = (tempos[-1] - tempos[0]) / max(1, len(tempos) - 1) if len(tempos) > 1 else 0.125

    def instante(slot: int) -> float:
        if slot < len(tempos):
            return tempos[slot]
        return (tempos[-1] if tempos else 0.0) + (slot - len(tempos) + 1) * passo

    for k, e in enumerate(base.eventos):
        inicio = instante(e.slot)
        prox = base.eventos[k + 1].slot if k + 1 < len(base.eventos) else e.slot + base.por_tempo
        fim = instante(e.fim if e.fim > e.slot else prox)
        velocidade = max(1, min(127, round(35 + 92 * e.forca)))
        ordem = list(reversed(e.notas)) if e.arpejo == "u" else e.notas
        for j, m in enumerate(ordem):
            atraso = 0.015 * j if e.arpejo else 0.0
            violao.notes.append(pretty_midi.Note(
                velocity=velocidade, pitch=m, start=inicio + atraso, end=max(fim, inicio + atraso + 0.05),
            ))
    pm.instruments.append(violao)
    saida = io.BytesIO()
    pm.write(saida)
    return saida.getvalue()
