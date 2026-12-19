export type Linha = { texto: string; acordes: [number, string][]; secao: string | null };
export type Cifra = { video_id: string; titulo: string; tom: string; bpm: number; linhas: Linha[]; url: string };
export type ItemHistorico = { video_id: string; titulo: string; tom: string; criado_em: number };
export type Etapa = "na fila" | "baixando" | "separando" | "acordes" | "letra" | "alinhando" | "pronto" | "erro";
export type Job = { job_id: string | null; video_id: string; url?: string; etapa: Etapa; mensagem: string };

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
  apagar: (id: string) => pedir<{ ok: true }>(`/api/cifras/${id}`, { method: "DELETE" }),
};
