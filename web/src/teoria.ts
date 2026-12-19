// Espelho de backend/astrocifras/teoria.py: a troca de tom acontece aqui, sem ir ao servidor.

const SUSTENIDOS = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];
const BEMOIS = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"];
const INDICE: Record<string, number> = {};
SUSTENIDOS.forEach((n, i) => (INDICE[n] = i));
BEMOIS.forEach((n, i) => (INDICE[n] = i));

const ACORDE = /^([A-G][#b]?)([^/]*)(?:\/([A-G][#b]?))?$/;
const TONS_BEMOL = new Set(["F", "Bb", "Eb", "Ab", "Db", "Dm", "Gm", "Cm", "Fm", "Bbm", "Ebm"]);
const FACEIS = new Set([
  "C", "D", "E", "G", "A", "Am", "Em", "Dm", "C7", "D7", "E7", "G7", "A7", "B7",
  "Am7", "Em7", "Dm7", "Dsus4", "Asus4", "Esus4", "Dsus2", "Asus2", "C7M", "G6",
]);

const mover = (nota: string, semitons: number, bemois: boolean) =>
  (bemois ? BEMOIS : SUSTENIDOS)[(((INDICE[nota] + semitons) % 12) + 12) % 12];

const conhecido = (nota: string | undefined) => nota === undefined || nota in INDICE;

export function transpor(acorde: string, semitons: number, bemois = false): string {
  const m = ACORDE.exec(acorde);
  if (!m) return acorde;
  const [, raiz, sufixo, baixo] = m;
  // Cb, E#: o regex aceita, a tabela não. Fica como a pessoa escreveu em vez de virar "undefined".
  if (!conhecido(raiz) || !conhecido(baixo)) return acorde;
  return mover(raiz, semitons, bemois) + sufixo + (baixo ? "/" + mover(baixo, semitons, bemois) : "");
}

export const usaBemois = (tom: string) => TONS_BEMOL.has(tom);

/** Transpõe o tom e escreve os acordes com a grafia do tom novo (Bb em Fá, A# em Fá#). */
export function tomTransposto(tom: string, semitons: number): string {
  if (!tom || semitons % 12 === 0) return tom;
  const menor = tom.endsWith("m");
  const raiz = menor ? tom.slice(0, -1) : tom;
  const sust = transpor(raiz, semitons) + (menor ? "m" : "");
  const bem = transpor(raiz, semitons, true) + (menor ? "m" : "");
  return TONS_BEMOL.has(bem) ? bem : sust;
}

export function sugerirCapo(acordes: string[]): number {
  const contagem = new Map<string, number>();
  for (const a of acordes) if (a !== "N") contagem.set(a, (contagem.get(a) ?? 0) + 1);
  if (contagem.size === 0) return 0;
  const pontos = (capo: number) =>
    [...contagem].reduce((s, [a, n]) => s + (FACEIS.has(transpor(a, -capo)) ? n : 0), 0);
  const total = [...contagem.values()].reduce((a, b) => a + b, 0);
  if (pontos(0) === total) return 0;
  let melhor = 0;
  for (let c = 1; c < 8; c++) if (pontos(c) > pontos(melhor)) melhor = c;
  return melhor;
}
