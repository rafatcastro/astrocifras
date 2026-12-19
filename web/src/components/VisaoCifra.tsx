import { useEffect, useMemo, useState } from "react";
import { api, type Cifra, type Linha } from "../api";
import { sugerirCapo, tomTransposto, transpor, usaBemois } from "../teoria";

type Props = {
  cifra: Cifra;
  rolador: React.RefObject<HTMLElement>;
  aoSalvar: (c: Cifra) => Promise<void>;
};

/** Coloca cada acorde na sua coluna; acordes colados empurram o seguinte, com um espaço. */
function colunas(acordes: [number, string][]): [number, string][] {
  const out: [number, string][] = [];
  let fim = -1;
  for (const [col, a] of acordes) {
    const c = Math.max(col, fim + 1);
    out.push([c, a]);
    fim = c + a.length;
  }
  return out;
}

function linhaDeAcordesEmTexto(acordes: [number, string][]): string {
  let s = "";
  for (const [c, a] of colunas(acordes)) s = s.padEnd(c) + a;
  return s;
}

function lerLinhaDeAcordes(texto: string): [number, string][] {
  return [...texto.matchAll(/\S+/g)].map((m) => [m.index ?? 0, m[0]]);
}

function LinhaDeAcordes({ acordes }: { acordes: [number, string][] }) {
  const partes: React.ReactNode[] = [];
  let pos = 0;
  colunas(acordes).forEach(([c, a], i) => {
    partes.push(" ".repeat(c - pos));
    partes.push(
      <b key={i} className="font-semibold text-caneta">
        {a}
      </b>,
    );
    pos = c + a.length;
  });
  return <div className="whitespace-pre">{partes}</div>;
}

const chave = (id: string) => `astrocifras.tom.${id}`;

export function VisaoCifra({ cifra, rolador, aoSalvar }: Props) {
  // O tom escolhido fica por música: quem canta num tom mais baixo não quer acertar de novo toda vez.
  const [semitons, setSemitons] = useState(() => Number(localStorage.getItem(chave(cifra.video_id)) ?? 0));
  const [rolando, setRolando] = useState(false);
  const [velocidade, setVelocidade] = useState(3);
  const [editando, setEditando] = useState<Linha[] | null>(null);
  const [salvando, setSalvando] = useState(false);

  useEffect(() => {
    localStorage.setItem(chave(cifra.video_id), String(semitons));
  }, [cifra.video_id, semitons]);

  const tom = tomTransposto(cifra.tom, semitons);
  const bemois = usaBemois(tom);
  const linhas = useMemo(
    () =>
      cifra.linhas.map((l) => ({
        ...l,
        acordes: l.acordes.map(([c, a]) => [c, transpor(a, semitons, bemois)] as [number, string]),
      })),
    [cifra.linhas, semitons, bemois],
  );
  const capo = useMemo(() => sugerirCapo(linhas.flatMap((l) => l.acordes.map(([, a]) => a))), [linhas]);
  const formaDoCapo = capo ? tomTransposto(tom, -capo) : "";

  // Rolagem automática: pixels por segundo, contínua, sem depender do bpm (que o reconhecimento erra).
  useEffect(() => {
    if (!rolando) return;
    let ultimo = performance.now();
    let resto = 0;
    let quadro = requestAnimationFrame(function passo(agora) {
      const el = rolador.current;
      if (el) {
        resto += ((agora - ultimo) / 1000) * velocidade * 8;
        const inteiro = Math.floor(resto);
        resto -= inteiro;
        el.scrollTop += inteiro;
        if (el.scrollTop + el.clientHeight >= el.scrollHeight - 1) setRolando(false);
      }
      ultimo = agora;
      quadro = requestAnimationFrame(passo);
    });
    return () => cancelAnimationFrame(quadro);
  }, [rolando, velocidade, rolador]);

  useEffect(() => {
    const tecla = (e: KeyboardEvent) => {
      if (editando || (e.target as HTMLElement).tagName === "INPUT") return;
      if (e.key === " ") {
        e.preventDefault();
        setRolando((r) => !r);
      } else if (e.key === "+" || e.key === "=") setSemitons((s) => s + 1);
      else if (e.key === "-") setSemitons((s) => s - 1);
    };
    window.addEventListener("keydown", tecla);
    return () => window.removeEventListener("keydown", tecla);
  }, [editando]);

  async function salvar() {
    if (!editando) return;
    setSalvando(true);
    // Edita no tom da tela e guarda no tom original: o ± tom continua valendo depois.
    const original = editando.map((l) => ({
      ...l,
      acordes: l.acordes.map(([c, a]) => [c, transpor(a, -semitons, usaBemois(cifra.tom))] as [number, string]),
    }));
    try {
      await aoSalvar({ ...cifra, linhas: original });
      setEditando(null);
    } finally {
      setSalvando(false);
    }
  }

  const normalizado = ((semitons % 12) + 12) % 12;
  return (
    <article className="pb-[40vh]">
      <header className="pt-10">
        <h1 className="max-w-[22ch] font-titulo text-[2.6rem] font-bold leading-[1.05] tracking-[-0.02em]">
          {cifra.titulo}
        </h1>
        <p className="mt-3 text-apagada">
          Tom <span className="font-cifra text-lg font-semibold text-caneta">{tom}</span>
          {cifra.bpm > 0 && <span className="ml-4">{Math.round(cifra.bpm)} bpm</span>}
          {capo > 0 && (
            <span className="ml-4">
              Capotraste na {capo}ª casa, forma de <span className="font-cifra text-caneta">{formaDoCapo}</span>
            </span>
          )}
          {cifra.url && (
            <button onClick={() => api.abrirVideo(cifra.url)} className="ml-4 underline decoration-linha underline-offset-4 hover:decoration-tinta">
              Abrir o vídeo
            </button>
          )}
        </p>
      </header>

      <div className="sticky top-0 z-10 -mx-2 mt-6 flex flex-wrap items-center gap-x-6 gap-y-2 border-b border-linha bg-papel/95 px-2 py-3 text-sm backdrop-blur-sm">
        <div className="flex items-center gap-1" role="group" aria-label="Tom">
          <button onClick={() => setSemitons((s) => s - 1)} className="h-8 w-8 rounded border border-linha bg-folha" aria-label="Meio tom abaixo">
            −
          </button>
          <span className="w-24 text-center tabular-nums">
            {normalizado === 0 ? "Tom original" : `${semitons > 0 ? "+" : ""}${semitons / 2} tom`}
          </span>
          <button onClick={() => setSemitons((s) => s + 1)} className="h-8 w-8 rounded border border-linha bg-folha" aria-label="Meio tom acima">
            +
          </button>
          {semitons !== 0 && (
            <button onClick={() => setSemitons(0)} className="ml-1 text-apagada underline underline-offset-4">
              Voltar
            </button>
          )}
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setRolando((r) => !r)}
            aria-pressed={rolando}
            className={`rounded border px-3 py-1.5 ${rolando ? "border-caneta bg-caneta text-white" : "border-linha bg-folha"}`}
          >
            {rolando ? "Parar a rolagem" : "Rolar sozinho"}
          </button>
          <label className="flex items-center gap-2 text-apagada">
            <span className="sr-only">Velocidade da rolagem</span>
            <input type="range" min={1} max={10} value={velocidade} onChange={(e) => setVelocidade(Number(e.target.value))} className="w-24 accent-caneta" />
          </label>
        </div>
        <div className="ml-auto">
          {editando ? (
            <span className="flex gap-2">
              <button onClick={() => setEditando(null)} className="rounded border border-linha px-3 py-1.5">
                Descartar
              </button>
              <button onClick={salvar} disabled={salvando} className="rounded bg-tinta px-3 py-1.5 font-medium text-folha disabled:opacity-50">
                {salvando ? "Salvando…" : "Salvar a cifra"}
              </button>
            </span>
          ) : (
            <button onClick={() => setEditando(linhas.map((l) => ({ ...l })))} className="rounded border border-linha bg-folha px-3 py-1.5">
              Corrigir a cifra
            </button>
          )}
        </div>
      </div>

      {editando ? (
        <div className="mt-6 space-y-3 font-cifra text-[15px]">
          <p className="font-corpo text-sm text-apagada">
            Em cada par, a primeira linha são os acordes, na coluna em que entram; a segunda é a letra.
          </p>
          {editando.map((l, i) => {
            const mudar = (novo: Partial<Linha>) =>
              setEditando((ls) => ls && ls.map((x, j) => (j === i ? { ...x, ...novo } : x)));
            return (
              <div key={i}>
                <input
                  value={linhaDeAcordesEmTexto(l.acordes)}
                  onChange={(e) => mudar({ acordes: lerLinhaDeAcordes(e.target.value) })}
                  spellCheck={false}
                  aria-label={`Acordes da linha ${i + 1}`}
                  className="block w-full bg-transparent font-semibold text-caneta focus:bg-folha focus:outline-none"
                />
                {(l.texto || !l.secao) && (
                  <input
                    value={l.texto}
                    onChange={(e) => mudar({ texto: e.target.value })}
                    aria-label={`Letra da linha ${i + 1}`}
                    className="block w-full bg-transparent focus:bg-folha focus:outline-none"
                  />
                )}
              </div>
            );
          })}
        </div>
      ) : (
        <div className="mt-6 font-cifra text-[16px] leading-[1.45]">
          {linhas.map((l, i) =>
            l.texto ? (
              <div key={i} className="mb-3">
                {l.acordes.length > 0 && <LinhaDeAcordes acordes={l.acordes} />}
                <div className="whitespace-pre-wrap">{l.texto}</div>
              </div>
            ) : (
              <div key={i} className="mb-4 whitespace-pre">
                {l.secao && <span className="mr-3 text-apagada">[{l.secao}]</span>}
                {l.acordes.map(([, a], j) => (
                  <b key={j} className="mr-4 font-semibold text-caneta">
                    {a}
                  </b>
                ))}
              </div>
            ),
          )}
        </div>
      )}
    </article>
  );
}
