import { useState } from "react";
import type { ItemHistorico } from "../api";

type Props = {
  itens: ItemHistorico[];
  atual: string | null;
  processando: string | null;
  aoEscolher: (id: string) => void;
  aoApagar: (id: string) => void;
};

export function Historico({ itens, atual, processando, aoEscolher, aoApagar }: Props) {
  // Dois cliques para apagar: o Tauri não mostra confirm() e apagar perde as edições da letra.
  const [confirmando, setConfirmando] = useState<string | null>(null);

  return (
    <nav aria-label="Músicas" className="flex h-full flex-col">
      <h2 className="px-5 pb-2 pt-6 font-titulo text-lg font-semibold">Músicas</h2>
      {itens.length === 0 && !processando && (
        <p className="px-5 text-sm text-apagada">As cifras que você tirar ficam aqui.</p>
      )}
      <ul className="flex-1 overflow-y-auto pb-6">
        {itens.map((m) => (
          <li key={m.video_id} className="group relative">
            <button
              onClick={() => aoEscolher(m.video_id)}
              aria-current={atual === m.video_id ? "page" : undefined}
              className={`block w-full px-5 py-2 pr-16 text-left text-[15px] leading-snug ${
                atual === m.video_id ? "bg-folha font-medium" : "hover:bg-folha/60"
              }`}
            >
              <span className="line-clamp-2">{m.titulo}</span>
              <span className="font-cifra text-[13px] text-caneta">{m.tom}</span>
            </button>
            <button
              onClick={() => (confirmando === m.video_id ? aoApagar(m.video_id) : setConfirmando(m.video_id))}
              onBlur={() => setConfirmando(null)}
              className={`absolute right-3 top-2 rounded px-1.5 py-0.5 text-xs ${
                confirmando === m.video_id
                  ? "bg-erro text-white"
                  : "text-apagada opacity-0 hover:text-erro focus:opacity-100 group-hover:opacity-100"
              }`}
            >
              {confirmando === m.video_id ? "Apagar?" : "Apagar"}
            </button>
          </li>
        ))}
      </ul>
    </nav>
  );
}
