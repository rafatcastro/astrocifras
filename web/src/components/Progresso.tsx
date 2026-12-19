import { useEffect, useState } from "react";
import type { Job } from "../api";

const PASSOS: [Job["etapa"], string][] = [
  ["baixando", "Baixando o áudio"],
  ["separando", "Separando a voz do instrumental"],
  ["acordes", "Reconhecendo os acordes e o tom"],
  ["letra", "Transcrevendo a letra"],
  ["alinhando", "Encaixando os acordes na letra"],
];

export function Progresso({ job, aoTentarDeNovo }: { job: Job; aoTentarDeNovo: () => void }) {
  const [inicio] = useState(() => Date.now());
  const [agora, setAgora] = useState(Date.now());
  useEffect(() => {
    const t = setInterval(() => setAgora(Date.now()), 1000);
    return () => clearInterval(t);
  }, []);

  if (job.etapa === "erro") {
    return (
      <section className="max-w-xl py-12" role="alert">
        <h2 className="font-titulo text-2xl font-semibold">Não deu para tirar a cifra</h2>
        <p className="mt-2 text-apagada">{job.mensagem || "O processamento parou sem dizer o motivo."}</p>
        <p className="mt-1 text-sm text-apagada">
          Confira se o vídeo é público e se há internet. Vídeos com restrição de idade não baixam.
        </p>
        <button onClick={aoTentarDeNovo} className="mt-5 rounded-md border border-tinta px-4 py-2 font-medium">
          Tentar de novo
        </button>
      </section>
    );
  }

  const atual = PASSOS.findIndex(([e]) => e === job.etapa);
  const segundos = Math.round((agora - inicio) / 1000);
  return (
    <section className="max-w-xl py-12" aria-live="polite">
      <h2 className="font-titulo text-2xl font-semibold">
        {job.etapa === "na fila" ? "Na fila, esperando a música anterior" : "Tirando a cifra"}
      </h2>
      <p className="mt-1 text-sm text-apagada">
        Leva de 1 a 3 minutos. Na primeira vez, os modelos ainda são baixados. {segundos}s
      </p>
      <ol className="mt-6 space-y-2">
        {PASSOS.map(([e, rotulo], i) => (
          <li
            key={e}
            className={`flex items-center gap-3 ${i < atual ? "text-apagada" : i === atual ? "font-medium" : "text-apagada/60"}`}
          >
            <span
              aria-hidden
              className={`h-2 w-2 rounded-full ${
                i < atual ? "bg-apagada" : i === atual ? "animate-pulse bg-caneta" : "border border-linha"
              }`}
            />
            {rotulo}
            {i < atual && <span className="sr-only">(feito)</span>}
          </li>
        ))}
      </ol>
    </section>
  );
}
