import * as alphaTab from "@coderline/alphatab";
import { useEffect, useRef, useState } from "react";
import { api, type Dedilhado as DadosDedilhado, type Faixa, type Padrao } from "../api";

type Props = { videoId: string; capo: number; rolador: React.RefObject<HTMLElement> };

const VELOCIDADES = [0.5, 0.6, 0.7, 0.75, 0.8, 0.9, 1, 1.1, 1.25];
const FAIXAS: [Faixa, string][] = [
  ["violao", "Violão do vídeo"],
  ["original", "Vídeo completo"],
  ["sintetizado", "Partitura sintetizada"],
];

const DEDOS: [string, string][] = [
  ["P", "polegar, nas cordas 6, 5 e 4 (o baixo)"],
  ["I", "indicador, na 3ª corda"],
  ["M", "médio, na 2ª corda"],
  ["A", "anelar, na 1ª corda"],
];

/** O padrão desenhado na grade de semicolcheias do compasso: cada coluna é uma semicolcheia. */
function GradeDoPadrao({ padrao, slots }: { padrao: Padrao; slots: number }) {
  const porSlot = new Map(padrao.passos.map((p) => [p.slot, p.dedos]));
  return (
    <div className="mt-2 flex font-cifra text-[13px]" aria-hidden>
      {Array.from({ length: slots }, (_, i) => (
        <div
          key={i}
          className={`flex h-12 w-7 flex-col items-center justify-start border-l pt-1 ${
            i % 4 === 0 ? "border-tinta/50" : "border-linha"
          }`}
        >
          {(porSlot.get(i) ?? "").split("+").map((d, j) =>
            d ? (
              <span key={j} className="font-semibold leading-tight text-caneta">
                {d}
              </span>
            ) : null,
          )}
        </div>
      ))}
    </div>
  );
}

function listaDeCompassos(ns: number[]): string {
  return ns.length > 12 ? `${ns.slice(0, 12).join(", ")} e mais ${ns.length - 12}` : ns.join(", ");
}

export function Dedilhado({ videoId, capo, rolador }: Props) {
  const [dados, setDados] = useState<DadosDedilhado | null>(null);
  const [erro, setErro] = useState("");
  const [tocando, setTocando] = useState(false);
  const [pronto, setPronto] = useState(false);
  const [velocidade, setVelocidade] = useState(1);
  // O som de verdade do vídeo é o jeito de conferir a transcrição: começa nele (a escolha fica salva).
  const [faixa, setFaixa] = useState<Faixa>(
    () => (localStorage.getItem("astrocifras.faixa") as Faixa | null) ?? "violao",
  );
  const [carregandoAudio, setCarregandoAudio] = useState(false);
  const [repetir, setRepetir] = useState(false);
  const audios = useRef(new Map<string, Uint8Array>());
  const [aviso, setAviso] = useState("");
  // Cada pedido de "Tirar o dedilhado" recomeça o acompanhamento (o efeito de busca depende dele).
  const [pedidos, setPedidos] = useState(0);
  const alvo = useRef<HTMLDivElement>(null);
  const tabApi = useRef<alphaTab.AlphaTabApi | null>(null);

  // Busca (e acompanha enquanto é gerado). O capo muda a tab: busca de novo.
  useEffect(() => {
    let vivo = true;
    let espera: ReturnType<typeof setTimeout>;
    async function buscar() {
      try {
        const d = await api.dedilhado(videoId, capo);
        if (!vivo) return;
        setDados(d);
        setErro("");
        if (d.estado === "gerando") espera = setTimeout(buscar, 2000);
      } catch (e) {
        if (!vivo) return;
        setErro((e as Error).message);
        // O servidor pode estar reiniciando: continua tentando em vez de prender a aba no erro.
        espera = setTimeout(buscar, 4000);
      }
    }
    buscar();
    return () => {
      vivo = false;
      clearTimeout(espera);
    };
  }, [videoId, capo, pedidos]);

  const tex = dados?.estado === "pronto" && !dados.vazio ? dados.alphatex : null;

  useEffect(() => {
    if (!tex || !alvo.current) return;
    if (!tabApi.current) {
      const a = new alphaTab.AlphaTabApi(alvo.current, {
        core: { fontDirectory: "/font/" },
        display: { scale: 0.95 },
        player: {
          enablePlayer: true,
          enableCursor: true,
          soundFont: "/soundfont/sonivox.sf2",
          scrollElement: rolador.current ?? undefined,
          // Com áudio do vídeo na partitura (backing track), toca ele; sem, o sintetizador.
          playerMode: alphaTab.PlayerMode.EnabledAutomatic,
        },
      } as alphaTab.json.SettingsJson);
      a.playerReady.on(() => setPronto(true));
      a.playerStateChanged.on((e) => setTocando(e.state === alphaTab.synth.PlayerState.Playing));
      a.error.on((e) => setAviso(`A partitura não abriu: ${e.message}`));
      tabApi.current = a;
    }
    const a = tabApi.current;
    const pronta = dados?.estado === "pronto" ? dados : null;
    let vivo = true;
    (async () => {
      const leitor = new alphaTab.importer.AlphaTexImporter();
      leitor.initFromString(tex, a.settings);
      const partitura = leitor.readScore();
      const nome = faixa === "sintetizado" ? null : faixa;
      if (nome && pronta?.audio[nome]) {
        // O áudio do vídeo toca no lugar do sintetizador; um ponto de sincronia por compasso (o instante real do
        // tempo forte) faz o cursor andar junto com quem toca, rubato incluído.
        try {
          setCarregandoAudio(true);
          let bytes = audios.current.get(nome);
          if (!bytes) {
            bytes = await api.audio(videoId, nome);
            audios.current.set(nome, bytes);
          }
          if (!vivo) return;
          partitura.backingTrack = new alphaTab.model.BackingTrack();
          partitura.backingTrack.rawAudioFile = bytes;
          partitura.applyFlatSyncPoints(
            pronta.sincronia.map((s) => ({
              barIndex: s.compasso,
              barPosition: s.posicao,
              barOccurence: 0,
              millisecondOffset: s.ms,
            })),
          );
        } catch (e) {
          setAviso((e as Error).message);
        } finally {
          if (vivo) setCarregandoAudio(false);
        }
      }
      if (!vivo) return;
      setPronto(false);
      a.renderScore(partitura, [0]);
    })();
    return () => {
      vivo = false;
    };
    // `dados` só entra pelo tex (a mesma resposta traz a sincronia e o áudio disponível).
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tex, rolador, faixa, videoId]);

  useEffect(() => localStorage.setItem("astrocifras.faixa", faixa), [faixa]);

  useEffect(() => {
    if (tabApi.current) tabApi.current.isLooping = repetir;
  }, [repetir]);

  useEffect(
    () => () => {
      tabApi.current?.destroy();
      tabApi.current = null;
    },
    [],
  );

  useEffect(() => {
    if (tabApi.current) tabApi.current.playbackSpeed = velocidade;
  }, [velocidade, pronto]);

  async function pedir() {
    setErro("");
    try {
      await api.pedirDedilhado(videoId);
      setDados({ estado: "gerando" });
      setPedidos((n) => n + 1);
    } catch (e) {
      setErro((e as Error).message);
    }
  }

  async function exportar(formato: "musicxml" | "mid") {
    setAviso("");
    try {
      await api.exportar(videoId, formato, capo);
      setAviso(formato === "mid" ? "MIDI salvo em Downloads." : "MusicXML salvo em Downloads.");
    } catch (e) {
      setAviso((e as Error).message);
    }
  }

  if (erro && !tex) return <p role="alert" className="mt-8 text-erro">{erro}</p>;
  if (!dados) return <p className="mt-8 text-apagada">Abrindo o dedilhado…</p>;

  if (dados.estado === "gerando")
    return (
      <section className="mt-8" aria-live="polite">
        <h2 className="font-titulo text-xl font-semibold">Tirando o dedilhado</h2>
        <p className="mt-1 text-apagada">
          Ouvindo nota por nota do violão. Leva menos de um minuto (na primeira vez, um pouco mais).
        </p>
      </section>
    );

  if (dados.estado !== "pronto")
    return (
      <section className="mt-8">
        <h2 className="font-titulo text-xl font-semibold">
          {dados.estado === "erro" ? "Não deu para tirar o dedilhado" : "Esta música ainda não tem dedilhado"}
        </h2>
        <p className="mt-1 max-w-[56ch] text-apagada">
          {dados.estado === "erro"
            ? dados.mensagem
            : "O app ouve o violão nota por nota e escreve a partitura, a tablatura e o padrão da mão direita."}
        </p>
        <button onClick={pedir} className="mt-4 rounded-md bg-tinta px-4 py-2 font-medium text-folha">
          {dados.estado === "erro" ? "Tentar de novo" : "Tirar o dedilhado"}
        </button>
      </section>
    );

  if (dados.vazio)
    return (
      <p className="mt-8 max-w-[56ch] text-apagada">
        Não achei as notas e o pulso do violão neste vídeo. O dedilhado funciona com voz e violão, ou violão solo.
      </p>
    );

  const slots = dados.tempos_por_compasso * 4;
  return (
    <section className="mt-6">
      {dados.padroes.length > 0 ? (
        <>
          <h2 className="font-titulo text-xl font-semibold">Padrões da mão direita</h2>
          <ul className="mt-3 space-y-5">
            {dados.padroes.slice(0, 4).map((p) => (
              <li key={p.nome}>
                <p>
                  <span className="font-medium">Padrão {p.nome}</span>
                  <span className="ml-3 font-cifra text-caneta">{p.texto}</span>
                </p>
                <GradeDoPadrao padrao={p} slots={slots} />
                <p className="mt-1 text-sm text-apagada">
                  {p.compassos.length} compassos: {listaDeCompassos(p.compassos)}
                </p>
              </li>
            ))}
          </ul>
          <dl className="mt-4 grid grid-cols-[auto_1fr] gap-x-3 text-sm text-apagada">
            {DEDOS.map(([d, t]) => (
              <div key={d} className="contents">
                <dt className="font-cifra font-semibold text-caneta">{d}</dt>
                <dd>{t}</dd>
              </div>
            ))}
          </dl>
        </>
      ) : (
        <p className="text-apagada">Nenhum desenho de mão direita se repete o bastante para virar padrão.</p>
      )}

      <div className="mt-8 flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-linha pb-3 text-sm">
        <button
          onClick={() => tabApi.current?.playPause()}
          disabled={!pronto}
          className={`rounded border px-3 py-1.5 ${tocando ? "border-caneta bg-caneta text-white" : "border-linha bg-folha"} disabled:opacity-50`}
        >
          {carregandoAudio || !pronto ? "Carregando o som…" : tocando ? "Pausar" : "Tocar"}
        </button>
        <label className="flex items-center gap-2 text-apagada">
          Ouvir
          <select
            value={faixa}
            onChange={(e) => {
              tabApi.current?.stop();
              setFaixa(e.target.value as Faixa);
            }}
            className="h-8 rounded border border-linha bg-folha px-2 text-tinta"
          >
            {FAIXAS.filter(([f]) => f === "sintetizado" || dados.audio[f]).map(([f, nome]) => (
              <option key={f} value={f}>
                {nome}
              </option>
            ))}
          </select>
        </label>
        <label className="flex items-center gap-2 text-apagada">
          Velocidade
          <select
            value={velocidade}
            onChange={(e) => setVelocidade(Number(e.target.value))}
            className="h-8 rounded border border-linha bg-folha px-2 text-tinta"
          >
            {VELOCIDADES.map((v) => (
              <option key={v} value={v}>
                {Math.round(v * 100)}%
              </option>
            ))}
          </select>
        </label>
        <label className="flex items-center gap-2 text-apagada">
          <input
            type="checkbox"
            checked={repetir}
            onChange={(e) => setRepetir(e.target.checked)}
            className="accent-caneta"
          />
          Repetir trecho
        </label>
        <span className="text-apagada">
          {dados.andamento.min === dados.andamento.max
            ? `${dados.andamento.medio} bpm`
            : `${dados.andamento.medio} bpm (de ${dados.andamento.min} a ${dados.andamento.max})`}
          , {dados.compassos} compassos
        </span>
        <span className="ml-auto flex gap-2">
          <button onClick={() => tabApi.current?.print()} className="rounded border border-linha bg-folha px-3 py-1.5">
            Imprimir
          </button>
          <button onClick={() => exportar("musicxml")} className="rounded border border-linha bg-folha px-3 py-1.5">
            MusicXML
          </button>
          <button onClick={() => exportar("mid")} className="rounded border border-linha bg-folha px-3 py-1.5">
            MIDI
          </button>
        </span>
      </div>
      {aviso && <p className="mt-2 text-sm text-apagada">{aviso}</p>}
      <p className="mt-3 text-sm text-apagada">
        Transcrito nota por nota: confira de ouvido. Arraste sobre a partitura para escolher um trecho; clique num
        compasso para tocar a partir dele. O tom é o da gravação; o capotraste escolhido muda as casas.
      </p>
      <div ref={alvo} className="mt-4 rounded-md bg-folha p-2" />
    </section>
  );
}
