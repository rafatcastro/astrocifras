import { useState } from "react";

export function EntradaLink({ aoEnviar, ocupado }: { aoEnviar: (url: string) => void; ocupado: boolean }) {
  const [url, setUrl] = useState("");
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        if (url.trim()) aoEnviar(url.trim());
        setUrl("");
      }}
      className="flex gap-2"
    >
      <label htmlFor="link" className="sr-only">Link do YouTube</label>
      <input
        id="link"
        value={url}
        onChange={(e) => setUrl(e.target.value)}
        placeholder="Cole o link de um vídeo do YouTube"
        autoComplete="off"
        spellCheck={false}
        className="min-w-0 flex-1 rounded-md border border-linha bg-folha px-3 py-2 text-[15px] placeholder:text-apagada focus:border-caneta focus:outline-none"
      />
      <button
        type="submit"
        disabled={!url.trim()}
        className="rounded-md bg-tinta px-4 py-2 text-[15px] font-medium text-folha disabled:opacity-40"
      >
        {ocupado ? "Pôr na fila" : "Tirar a cifra"}
      </button>
    </form>
  );
}
