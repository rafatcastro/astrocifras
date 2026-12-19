export type Linha = { texto: string; acordes: [number, string][]; secao: string | null };
export type Cifra = { video_id: string; titulo: string; tom: string; bpm: number; linhas: Linha[]; url: string };
export type ItemHistorico = { video_id: string; titulo: string; tom: string; criado_em: number };
export type Etapa =
  | "na fila" | "baixando" | "separando" | "acordes" | "letra" | "alinhando" | "dedilhado" | "pronto" | "erro";
export type Padrao = { nome: string; texto: string; passos: { slot: number; dedos: string }[]; compassos: number[] };
export type Dedilhado =
  | { estado: "gerando" | "ausente" }
  | { estado: "erro"; mensagem: string }
  | {
      estado: "pronto"; vazio: boolean; padroes: Padrao[]; compassos: number; bpm: number;
      andamento: { medio: number; min: number; max: number };
      tempos_por_compasso: number; alphatex: string;
      sincronia: { compasso: number; posicao: number; ms: number }[];
      audio: { violao: boolean; original: boolean };
    };
export type Faixa = "violao" | "original" | "sintetizado";
export type Job = { job_id: string | null; video_id: string; url?: string; etapa: Etapa; mensagem: string; tipo?: "cifra" | "dedilhado" };

async function pedir<T>(caminho: string, init?: RequestInit): Promise<T> {
  const r = await fetch(caminho, { headers: { "Content-Type": "application/json" }, ...init });
  if (!r.ok) {
    const corpo = await r.json().catch(() => ({}));
    throw new Error(corpo.detail ?? `Erro ${r.status}`);
  }
  return r.json();
}

export const api = {
  criarJob: (url: string) => pedir<Job>("/api/jobs", { method: "POST", body: JSON.stringify({ url }) }),
  job: (id: string) => pedir<Job>(`/api/jobs/${id}`),
  jobsAtivos: () => pedir<Job[]>("/api/jobs"),
  historico: () => pedir<ItemHistorico[]>("/api/cifras"),
  cifra: (id: string) => pedir<Cifra>(`/api/cifras/${id}`),
  salvar: (c: Cifra) => pedir<{ ok: true }>(`/api/cifras/${c.video_id}`, { method: "PUT", body: JSON.stringify(c) }),
  abrirVideo: (url: string) => pedir<{ ok: true }>("/api/abrir", { method: "POST", body: JSON.stringify({ url }) }),
  dedilhado: (id: string, capo: number) => pedir<Dedilhado>(`/api/dedilhado/${id}?capo=${capo}`),
  pedirDedilhado: (id: string) => pedir<Job>(`/api/dedilhado/${id}`, { method: "POST" }),
  exportar: (id: string, formato: "musicxml" | "mid", capo: number) =>
    pedir<{ ok: true }>(`/api/dedilhado/${id}/exportar`, { method: "POST", body: JSON.stringify({ formato, capo }) }),
  audio: async (id: string, faixa: "violao" | "original") => {
    const r = await fetch(`/api/dedilhado/${id}/audio?faixa=${faixa}`);
    if (!r.ok) throw new Error("O áudio do vídeo não está mais guardado. Tire o dedilhado de novo.");
    return new Uint8Array(await r.arrayBuffer());
  },
  apagar: (id: string) => pedir<{ ok: true }>(`/api/cifras/${id}`, { method: "DELETE" }),
};
