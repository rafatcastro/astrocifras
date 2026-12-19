import { useCallback, useEffect, useRef, useState } from "react";
import { api, type Cifra, type ItemHistorico, type Job } from "./api";
import { EntradaLink } from "./components/EntradaLink";
import { Conta } from "./components/Conta";
import { Historico } from "./components/Historico";
import { Progresso } from "./components/Progresso";
import { VisaoCifra } from "./components/VisaoCifra";

export default function App() {
  const [historico, setHistorico] = useState<ItemHistorico[]>([]);
  const [job, setJob] = useState<Job | null>(null);
  const [cifra, setCifra] = useState<Cifra | null>(null);
  const [aviso, setAviso] = useState("");
  const rolador = useRef<HTMLElement>(null);

  const recarregar = useCallback(() => api.historico().then(setHistorico).catch(() => {}), []);

  const abrir = useCallback(async (id: string) => {
    setAviso("");
    try {
      setCifra(await api.cifra(id));
      localStorage.setItem("astrocifras.ultima", id);
      rolador.current?.scrollTo({ top: 0 });
    } catch (e) {
      setAviso((e as Error).message);
    }
  }, []);

  useEffect(() => {
    recarregar();
    // Reabrir o app volta para a música que estava aberta: é a que a pessoa está tocando.
    const ultima = localStorage.getItem("astrocifras.ultima");
    if (ultima) api.cifra(ultima).then(setCifra).catch(() => localStorage.removeItem("astrocifras.ultima"));
    // Fechar e reabrir a janela no meio do processamento não perde o andamento.
    // Só a cifra ainda por sair: o dedilhado (pedido à parte, ou o que segue a cifra pronta) a aba Dedilhado acompanha.
    api
      .jobsAtivos()
      .then((js) => {
        const pendente = js.find((j) => j.tipo !== "dedilhado" && j.etapa !== "dedilhado");
        if (pendente) setJob(pendente);
      })
      .catch(() => {});
  }, [recarregar]);

  useEffect(() => {
    if (!job?.job_id || job.etapa === "pronto" || job.etapa === "erro") return;
    const t = setInterval(async () => {
      try {
        const j = await api.job(job.job_id!);
        setJob(j);
        // Na etapa "dedilhado" a cifra já está salva: abre, e a aba Dedilhado acompanha o resto.
        if (j.etapa === "pronto" || j.etapa === "dedilhado") {
          setJob(null);
          await recarregar();
          await abrir(j.video_id);
        }
      } catch {
        /* o servidor reiniciou: tenta de novo no próximo tique */
      }
    }, 1200);
    return () => clearInterval(t);
  }, [job, recarregar, abrir]);

  async function enviar(url: string) {
    setAviso("");
    try {
      const j = await api.criarJob(url);
      if (j.etapa === "pronto") await abrir(j.video_id);
      else {
        setJob(j);
        setCifra(null);
      }
    } catch (e) {
      setAviso((e as Error).message);
    }
  }

  async function apagar(id: string) {
    await api.apagar(id);
    if (cifra?.video_id === id) setCifra(null);
    if (localStorage.getItem("astrocifras.ultima") === id) localStorage.removeItem("astrocifras.ultima");
    recarregar();
  }

  async function salvar(c: Cifra) {
    await api.salvar(c);
    setCifra(c);
    recarregar();
  }

  const processando = job && job.etapa !== "pronto" && job.etapa !== "erro" ? job.video_id : null;
  return (
    <div className="flex h-full">
      <aside className="flex w-60 shrink-0 flex-col border-r border-linha">
        <div className="min-h-0 flex-1">
        <Historico
          itens={historico}
          atual={cifra?.video_id ?? null}
          processando={processando}
          aoEscolher={(id) => {
            if (job?.etapa === "erro") setJob(null);
            abrir(id);
          }}
          aoApagar={apagar}
        />
        </div>
        <Conta aoChegarDaConta={recarregar} />
      </aside>
      <main ref={rolador} className="flex-1 overflow-y-auto">
        <div className="mx-auto max-w-[46rem] px-8">
          <div className="pt-6">
            <EntradaLink aoEnviar={enviar} ocupado={!!processando} />
            {aviso && <p role="alert" className="mt-2 text-sm text-erro">{aviso}</p>}
          </div>
          {job && (!cifra || job.etapa === "erro") ? (
            <Progresso key={job.job_id ?? ""} job={job} aoTentarDeNovo={() => job.url && enviar(job.url)} />
          ) : cifra ? (
            <VisaoCifra key={cifra.video_id} cifra={cifra} rolador={rolador} aoSalvar={salvar} />
          ) : (
            <section className="py-16">
              <h1 className="font-titulo text-[2.6rem] font-bold leading-[1.05] tracking-[-0.02em]">
                Cole um link e toque junto
              </h1>
              <p className="mt-3 max-w-[52ch] text-apagada">
                O Astrocifras ouve o vídeo, separa a voz, reconhece os acordes e escreve a cifra com a letra.
                Funciona melhor com voz e violão. Confira de ouvido: os acordes acertam na maior parte, não em tudo.
              </p>
            </section>
          )}
        </div>
      </main>
    </div>
  );
}
