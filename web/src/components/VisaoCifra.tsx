import { useEffect, useMemo, useState } from "react";
import { api, type Cifra, type Linha } from "../api";
import { sugerirCapo, tomTransposto, transpor, usaBemois } from "../teoria";
import { DiagramaAcorde } from "./DiagramaAcorde";
import { Dedilhado } from "./Dedilhado";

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
const chaveCapo = (id: string) => `astrocifras.capo.${id}`;

export function VisaoCifra({ cifra, rolador, aoSalvar }: Props) {
  // O tom escolhido fica por música: quem canta num tom mais baixo não quer acertar de novo toda vez.
  const [semitons, setSemitons] = useState(() => Number(localStorage.getItem(chave(cifra.video_id)) ?? 0));
  const [rolando, setRolando] = useState(false);
  const [velocidade, setVelocidade] = useState(3);
  const [editando, setEditando] = useState<Linha[] | null>(null);
  const [salvando, setSalvando] = useState(false);
  const [aba, setAba] = useState<"cifra" | "dedilhado">(
    () => (localStorage.getItem("astrocifras.aba") as "cifra" | "dedilhado") ?? "cifra",
  );
  useEffect(() => localStorage.setItem("astrocifras.aba", aba), [aba]);

  // Casa do capotraste que a pessoa usa (a do vídeo): os acordes passam a ser a forma da mão.
  const [capo, setCapo] = useState(() => Number(localStorage.getItem(chaveCapo(cifra.video_id)) ?? 0));

  // Tom e capo moram no servidor (e sobem para a conta); o localStorage só abre a música já no lugar certo.
  const [prefsCarregadas, setPrefsCarregadas] = useState(false);
  useEffect(() => {
    let vivo = true;
    api
      .preferencias(cifra.video_id)
      .then((p) => {
        if (!vivo) return;
        // Sem nada salvo, vale o que estava no localStorage (de antes da conta): o efeito abaixo o envia.
        if (p.salvo) {
          setSemitons(p.semitons);
          setCapo(p.capo);
        }
      })
      .catch(() => {})
      .finally(() => vivo && setPrefsCarregadas(true));
    return () => {
      vivo = false;
    };
  }, [cifra.video_id]);

  useEffect(() => {
    localStorage.setItem(chave(cifra.video_id), String(semitons));
    localStorage.setItem(chaveCapo(cifra.video_id), String(capo));
    if (!prefsCarregadas) return;
    const t = setTimeout(() => api.salvarPreferencias(cifra.video_id, { capo, semitons }).catch(() => {}), 500);
    return () => clearTimeout(t);
  }, [cifra.video_id, semitons, capo, prefsCarregadas]);

  // O dedilhado fica no tom da gravação: lá, o ± tom não vale (só o capo).
  const semitonsVisiveis = aba === "dedilhado" ? 0 : semitons;
  const tom = tomTransposto(cifra.tom, semitonsVisiveis);
  const forma = tomTransposto(tom, -capo);
  const bemois = usaBemois(forma);
  const deslocamento = semitonsVisiveis - capo;
  const linhas = useMemo(
    () =>
      cifra.linhas.map((l) => ({
        ...l,
        acordes: l.acordes.map(([c, a]) => [c, transpor(a, deslocamento, bemois)] as [number, string]),
      })),
    [cifra.linhas, deslocamento, bemois],
  );
  // A sugestão olha o som (sem capo): é o que diz em que casa a música fica fácil.
  const sugestao = useMemo(
    () => sugerirCapo(cifra.linhas.flatMap((l) => l.acordes.map(([, a]) => transpor(a, semitons)))),
    [cifra.linhas, semitons],
  );
  const usados = useMemo(() => {
    const vistos: string[] = [];
    for (const l of linhas) for (const [, a] of l.acordes) if (a !== "N" && !vistos.includes(a)) vistos.push(a);
    return vistos;
  }, [linhas]);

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
      acordes: l.acordes.map(([c, a]) => [c, transpor(a, -deslocamento, usaBemois(cifra.tom))] as [number, string]),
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

          {cifra.url && (
            <button onClick={() => api.abrirVideo(cifra.url)} className="ml-4 underline decoration-linha underline-offset-4 hover:decoration-tinta">
              Abrir o vídeo
            </button>
          )}
        </p>
      </header>

      {capo > 0 && (
        <p className="mt-5 text-lg font-medium">
          Capotraste na {capo}ª casa
          <span className="ml-2 font-normal text-apagada">
            (forma de <span className="font-cifra text-caneta">{forma}</span>)
          </span>
        </p>
      )}

      {usados.length > 0 && (
        <section aria-label="Acordes da música" className="mt-6 flex flex-wrap gap-x-4 gap-y-5">
          {usados.map((a) => (
            <DiagramaAcorde key={a} nome={a} />
          ))}
        </section>
      )}

      <div role="tablist" aria-label="O que mostrar" className="mt-8 flex gap-6 border-b border-linha">
        {(["cifra", "dedilhado"] as const).map((a) => (
          <button
            key={a}
            role="tab"
            aria-selected={aba === a}
            disabled={!!editando}
            onClick={() => {
              setRolando(false);
              setAba(a);
            }}
            className={`-mb-px border-b-2 pb-2 font-titulo text-lg font-semibold ${
              aba === a ? "border-caneta text-tinta" : "border-transparent text-apagada hover:text-tinta"
            }`}
          >
            {a === "cifra" ? "Cifra" : "Dedilhado"}
          </button>
        ))}
      </div>

      <div className="sticky top-0 z-10 -mx-2 mt-2 flex flex-wrap items-center gap-x-6 gap-y-2 border-b border-linha bg-papel/95 px-2 py-3 text-sm backdrop-blur-sm">
        {aba === "cifra" && (
        <div className="flex items-center gap-1" role="group" aria-label="Tom">
          <button disabled={!!editando} onClick={() => setSemitons((s) => s - 1)} className="h-8 w-8 rounded border border-linha bg-folha" aria-label="Meio tom abaixo">
            −
          </button>
          <span className="w-24 text-center tabular-nums">
            {normalizado === 0 ? "Tom original" : `${semitons > 0 ? "+" : ""}${semitons / 2} tom`}
          </span>
          <button disabled={!!editando} onClick={() => setSemitons((s) => s + 1)} className="h-8 w-8 rounded border border-linha bg-folha" aria-label="Meio tom acima">
            +
          </button>
          {semitons !== 0 && (
            <button disabled={!!editando} onClick={() => setSemitons(0)} className="ml-1 text-apagada underline underline-offset-4">
              Voltar
            </button>
          )}
        </div>
        )}
        <div className="flex items-center gap-2">
          <label htmlFor="capo" className="text-apagada">Capotraste</label>
          <select
            id="capo"
            value={capo}
            disabled={!!editando}
            onChange={(e) => setCapo(Number(e.target.value))}
            className="h-8 rounded border border-linha bg-folha px-2"
          >
            <option value={0}>Sem</option>
            {[1, 2, 3, 4, 5, 6, 7, 8, 9].map((c) => (
              <option key={c} value={c}>
                {c}ª casa
              </option>
            ))}
          </select>
          {sugestao > 0 && capo !== sugestao && !editando && (
            <button onClick={() => setCapo(sugestao)} className="text-apagada underline underline-offset-4">
              Sugestão: {sugestao}ª
            </button>
          )}
        </div>
        {aba === "cifra" && (
        <>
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
        </>
        )}
      </div>

      {aba === "dedilhado" ? (
        <Dedilhado videoId={cifra.video_id} capo={capo} rolador={rolador} />
      ) : editando ? (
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
