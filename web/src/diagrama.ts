// Como montar cada acorde no violão: casas e dedos, para desenhar o diagrama.
// Formas abertas vêm de uma tabela; o resto sai com pestana a partir da forma de Mi ou de Lá,
// como o violonista acharia no braço. Sem dependências: o teste roda direto no Node.

export type Diagrama = {
  nome: string;
  casas: number[]; // da 6ª corda (Mi grave) à 1ª; -1 = não toca, 0 = solta
  dedos: number[]; // 0 = sem dedo
  pestana: { casa: number; de: number; ate: number } | null;
  primeiraCasa: number; // casa mostrada no topo do desenho (1 = com o capotraste/pestana do braço)
};

const NOTAS: Record<string, number> = {
  C: 0, "C#": 1, Db: 1, D: 2, "D#": 3, Eb: 3, E: 4, F: 5, "F#": 6, Gb: 6,
  G: 7, "G#": 8, Ab: 8, A: 9, "A#": 10, Bb: 10, B: 11,
};

const X = -1;

// Formas abertas clássicas (C, D, G e as que a pestana não cobre bem).
const ABERTOS: Record<string, number[]> = {
  C: [X, 3, 2, 0, 1, 0], C7: [X, 3, 2, 3, 1, 0], C7M: [X, 3, 2, 0, 0, 0], C6: [X, 3, 2, 2, 1, 0],
  D: [X, X, 0, 2, 3, 2], Dm: [X, X, 0, 2, 3, 1], D7: [X, X, 0, 2, 1, 2], Dm7: [X, X, 0, 2, 1, 1],
  D7M: [X, X, 0, 2, 2, 2], Dsus4: [X, X, 0, 2, 3, 3], Dsus2: [X, X, 0, 2, 3, 0], D6: [X, X, 0, 2, 0, 2],
  G: [3, 2, 0, 0, 0, 3], G7: [3, 2, 0, 0, 0, 1], G7M: [3, 2, 0, 0, 0, 2], G6: [3, 2, 0, 0, 0, 0],
  B7: [X, 2, 1, 2, 0, 2],
};

// Desenho relativo à casa da pestana (0 = a própria pestana).
const FORMA_DE_MI: Record<string, number[]> = {
  "": [0, 2, 2, 1, 0, 0], m: [0, 2, 2, 0, 0, 0], "7": [0, 2, 0, 1, 0, 0], m7: [0, 2, 0, 0, 0, 0],
  "7M": [0, 2, 1, 1, 0, 0], sus4: [0, 2, 2, 2, 0, 0], "m(7M)": [0, 2, 1, 0, 0, 0],
};
const FORMA_DE_LA: Record<string, number[]> = {
  "": [X, 0, 2, 2, 2, 0], m: [X, 0, 2, 2, 1, 0], "7": [X, 0, 2, 0, 2, 0], m7: [X, 0, 2, 0, 1, 0],
  "7M": [X, 0, 2, 1, 2, 0], sus4: [X, 0, 2, 2, 3, 0], sus2: [X, 0, 2, 2, 0, 0], "6": [X, 0, 2, 2, 2, 2],
  m6: [X, 0, 2, 2, 1, 2], "m(7M)": [X, 0, 2, 1, 1, 0], "+": [X, 0, 3, 2, 2, 1], "°": [X, 0, 1, 2, 1, X],
  "°7": [X, 0, 1, 2, 1, 2], "m7(b5)": [X, 0, 1, 0, 1, X],
};

// Extensões que não têm desenho próprio aqui caem no acorde de base (o 9 some, a sétima fica).
const SIMPLIFICAR: Record<string, string> = {
  "9": "7", "7M(9)": "7M", "m7(9)": "m7", "add9": "", "m(add9)": "m", "7(9)": "7", "maj7": "7M",
};

const ACORDE = /^([A-G][#b]?)([^/]*)(?:\/[A-G][#b]?)?$/;

function qualidade(sufixo: string): string {
  if (sufixo in FORMA_DE_LA || sufixo in FORMA_DE_MI) return sufixo;
  if (sufixo in SIMPLIFICAR) return SIMPLIFICAR[sufixo];
  return sufixo.startsWith("m") && !sufixo.startsWith("maj") ? "m" : "";
}

/** Dedos: pestana com o indicador; o resto por casa e da corda grave para a aguda, 1 a 4. */
function dedos(casas: number[], pestana: Diagrama["pestana"]): number[] {
  const out = casas.map(() => 0);
  let proximo = 1;
  if (pestana) {
    for (let i = pestana.de; i <= pestana.ate; i++) if (casas[i] === pestana.casa) out[i] = 1;
    proximo = 2;
  }
  const resto = casas
    .map((c, i) => ({ c, i }))
    .filter(({ c, i }) => c > 0 && out[i] === 0)
    .sort((a, b) => a.c - b.c || a.i - b.i);
  for (const { i } of resto) out[i] = Math.min(proximo++, 4);
  return out;
}

function montar(nome: string, casas: number[], comPestana: boolean): Diagrama {
  const tocadas = casas.filter((c) => c > 0);
  const menor = tocadas.length ? Math.min(...tocadas) : 0;
  const maior = tocadas.length ? Math.max(...tocadas) : 0;
  let pestana: Diagrama["pestana"] = null;
  if (comPestana && menor > 0) {
    const naCasa = casas.map((c, i) => (c === menor ? i : -1)).filter((i) => i >= 0);
    if (naCasa.length >= 2) pestana = { casa: menor, de: naCasa[0], ate: casas.length - 1 };
  }
  return { nome, casas, dedos: dedos(casas, pestana), pestana, primeiraCasa: maior <= 4 ? 1 : menor };
}

export function diagrama(nome: string): Diagrama | null {
  const m = ACORDE.exec(nome);
  if (!m) return null;
  const [, raiz, sufixo] = m;
  const nota = NOTAS[raiz];
  if (nota === undefined) return null;

  const qual = qualidade(sufixo);
  // A tabela de abertos usa sustenido/natural; Bb e A# caem no mesmo lugar.
  const natural = Object.keys(NOTAS).find((k) => NOTAS[k] === nota && !k.endsWith("b"))!;
  const aberto = ABERTOS[natural + qual] ?? ABERTOS[natural + sufixo];
  if (aberto) return montar(nome, aberto, false);

  const opcoes: { casa: number; forma: number[] }[] = [];
  const mi = FORMA_DE_MI[qual];
  if (mi) opcoes.push({ casa: (nota - 4 + 12) % 12, forma: mi });
  const la = FORMA_DE_LA[qual];
  if (la) opcoes.push({ casa: (nota - 9 + 12) % 12, forma: la });
  if (!opcoes.length) return null;
  // A posição mais perto da cabeça do braço: é a que o violonista usa.
  const { casa, forma } = opcoes.sort((a, b) => a.casa - b.casa)[0];
  return montar(nome, forma.map((c) => (c < 0 ? X : c + casa)), casa > 0);
}
