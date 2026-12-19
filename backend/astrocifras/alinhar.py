"""Junta os acordes (com tempo) e as palavras (com tempo) numa cifra."""

from __future__ import annotations

import bisect

from .modelos import Cifra, Linha, Palavra, SegmentoAcorde

# Linha longa demais quebra mesmo sem pausa: ninguém lê uma estrofe inteira numa linha só.
MAX_CARACTERES = 48
# Trecho sem voz mais curto que isso não vira linha própria: é respiro entre frases.
GAP_SEM_VOZ = 3.0
ACORDES_POR_LINHA = 8


def _juntar_iguais(segs: list[SegmentoAcorde]) -> list[SegmentoAcorde]:
    out: list[SegmentoAcorde] = []
    for s in segs:
        if out and out[-1].rotulo == s.rotulo:
            out[-1] = SegmentoAcorde(out[-1].inicio, s.fim, s.rotulo)
        else:
            out.append(SegmentoAcorde(s.inicio, s.fim, s.rotulo))
    return out


def limpar(segs: list[SegmentoAcorde], minimo: float = 0.4) -> list[SegmentoAcorde]:
    """Tira os acordes curtos (o reconhecimento "treme" nas passagens) e junta os vizinhos iguais."""
    segs = _juntar_iguais(segs)
    out: list[SegmentoAcorde] = []
    for s in segs:
        if s.fim - s.inicio < minimo and out:
            # O tempo do curto vai para o anterior: a música não fica com buraco.
            out[-1] = SegmentoAcorde(out[-1].inicio, s.fim, out[-1].rotulo)
        else:
            out.append(s)
    return _juntar_iguais(out)


def quantizar(segs: list[SegmentoAcorde], batidas: list[float]) -> list[SegmentoAcorde]:
    """Puxa cada troca de acorde para a batida mais próxima."""
    if not batidas or not segs:
        return segs

    def perto(t: float) -> float:
        i = bisect.bisect_left(batidas, t)
        candidatos = batidas[max(0, i - 1) : i + 1]
        return min(candidatos, key=lambda b: abs(b - t))

    inicios = [segs[0].inicio] + [perto(s.inicio) for s in segs[1:]]
    out = []
    for i, s in enumerate(segs):
        fim = inicios[i + 1] if i + 1 < len(segs) else s.fim
        if fim > inicios[i]:
            out.append(SegmentoAcorde(inicios[i], fim, s.rotulo))
    return _juntar_iguais(out)


def _acorde_em(segs: list[SegmentoAcorde], t: float) -> str | None:
    for s in segs:
        if s.inicio <= t < s.fim:
            return s.rotulo
    return None


def _quebrar_em_frases(palavras: list[Palavra], pausa: float) -> list[list[Palavra]]:
    frases: list[list[Palavra]] = []
    for p in palavras:
        if not p.texto.strip():
            continue
        if frases:
            atual = frases[-1]
            tamanho = sum(len(x.texto.strip()) + 1 for x in atual)
            # O Whisper escreve maiúscula no começo de cada frase: é a quebra que a pausa não pega
            # quando o cantor emenda um verso no outro.
            frase_nova = p.texto.strip()[:1].isupper() and len(atual) >= 2
            if (p.inicio - atual[-1].fim <= pausa and not frase_nova
                    and tamanho + len(p.texto.strip()) <= MAX_CARACTERES):
                atual.append(p)
                continue
        frases.append([p])
    return frases


def _sem_repetir(acordes: list[str]) -> list[str]:
    out: list[str] = []
    for a in acordes:
        if a != "N" and (not out or out[-1] != a):
            out.append(a)
    return out


def _linhas_de_acordes(acordes: list[str], secao: str | None) -> list[Linha]:
    acordes = _sem_repetir(acordes)
    linhas = []
    for i in range(0, len(acordes), ACORDES_POR_LINHA):
        pedaco = acordes[i : i + ACORDES_POR_LINHA]
        pos, coluna = [], 0
        for a in pedaco:
            pos.append((coluna, a))
            coluna += len(a) + 2
        linhas.append(Linha(texto="", acordes=pos, secao=secao if i == 0 else None))
    return linhas


def _trecho_sem_voz(segs, de: float, ate: float, secao: str | None) -> list[Linha]:
    acordes = [s.rotulo for s in segs if s.fim > de and s.inicio < ate]
    return _linhas_de_acordes(acordes, secao)


def _linha_cantada(frase: list[Palavra], segs: list[SegmentoAcorde]) -> Linha:
    textos = [p.texto.strip() for p in frase]
    colunas, c = [], 0
    for t in textos:
        colunas.append(c)
        c += len(t) + 1
    texto = " ".join(textos)

    marcas: list[tuple[int, str]] = []
    primeiro = _acorde_em(segs, frase[0].inicio)
    if primeiro and primeiro != "N":
        marcas.append((0, primeiro))
    inicio, fim = frase[0].inicio, frase[-1].fim
    for s in segs:
        if not (inicio < s.inicio < fim) or s.rotulo == "N":
            continue
        # A palavra que está tocando na troca; se a troca cai entre palavras, a próxima.
        alvo = next((i for i, p in enumerate(frase) if p.inicio <= s.inicio < p.fim), None)
        if alvo is None:
            alvo = next((i for i, p in enumerate(frase) if p.inicio >= s.inicio), len(frase) - 1)
        col = colunas[alvo]
        if marcas and marcas[-1][0] == col:
            marcas[-1] = (col, s.rotulo)  # duas trocas na mesma palavra: fica a última
        else:
            marcas.append((col, s.rotulo))
    return Linha(texto=texto, acordes=marcas)


def montar_linhas(palavras: list[Palavra], segs: list[SegmentoAcorde], pausa: float = 0.8) -> list[Linha]:
    frases = _quebrar_em_frases(palavras, pausa)
    if not frases:
        return _linhas_de_acordes([s.rotulo for s in segs], None)

    fim_da_musica = segs[-1].fim if segs else frases[-1][-1].fim
    linhas: list[Linha] = []
    if frases[0][0].inicio >= GAP_SEM_VOZ:
        linhas += _trecho_sem_voz(segs, 0.0, frases[0][0].inicio, "Intro")
    for i, frase in enumerate(frases):
        linhas.append(_linha_cantada(frase, segs))
        fim = frase[-1].fim
        proximo = frases[i + 1][0].inicio if i + 1 < len(frases) else fim_da_musica
        if proximo - fim >= GAP_SEM_VOZ:
            secao = "Final" if i + 1 == len(frases) else None
            linhas += _trecho_sem_voz(segs, fim, proximo, secao)
    return linhas


def _linha_de_acordes_em_texto(acordes: list[tuple[int, str]]) -> str:
    out = ""
    for col, a in acordes:
        # Acordes colados (palavras curtas) empurram o seguinte para a direita, com um espaço.
        col = max(col, len(out) + 1 if out else 0)
        out = out.ljust(col) + a
    return out


def cifra_em_texto(cifra: Cifra) -> str:
    partes = [cifra.titulo, f"Tom: {cifra.tom}", ""]
    for l in cifra.linhas:
        if not l.texto:
            acordes = "  ".join(a for _, a in l.acordes)
            partes.append(f"[{l.secao}] {acordes}" if l.secao else acordes)
            continue
        if l.acordes:
            partes.append(_linha_de_acordes_em_texto(l.acordes))
        partes.append(l.texto)
    return "\n".join(partes) + "\n"
