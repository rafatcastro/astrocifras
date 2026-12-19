"""As estruturas que passam de uma etapa do pipeline para a outra."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class SegmentoAcorde:
    inicio: float
    fim: float
    rotulo: str  # "Am", "G7", "N" (sem acorde)


@dataclass
class Palavra:
    texto: str
    inicio: float
    fim: float


@dataclass
class Linha:
    texto: str  # "" numa linha só de acordes
    acordes: list[tuple[int, str]]  # (coluna do caractere, acorde)
    secao: str | None = None  # "Intro", "Final"... nas linhas sem voz


@dataclass
class Cifra:
    video_id: str
    titulo: str
    tom: str
    bpm: float
    linhas: list[Linha] = field(default_factory=list)
    url: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> Cifra:
        linhas = [
            Linha(texto=l["texto"], acordes=[(int(p), str(a)) for p, a in l["acordes"]], secao=l.get("secao"))
            for l in d.get("linhas", [])
        ]
        return cls(
            video_id=d["video_id"], titulo=d.get("titulo", ""), tom=d.get("tom", ""),
            bpm=float(d.get("bpm", 0)), linhas=linhas, url=d.get("url", ""),
        )
