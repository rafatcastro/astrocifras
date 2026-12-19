import { useEffect, useRef, useState } from "react";
import { api, type Conta as DadosConta } from "../api";

type Props = { aoChegarDaConta: () => void };

/** Entrar com o Google e o estado da cópia na conta, no pé da lista de músicas. */
export function Conta({ aoChegarDaConta }: Props) {
  const [conta, setConta] = useState<DadosConta | null>(null);
  const [esperando, setEsperando] = useState(false); // login aberto no navegador
  const [saindo, setSaindo] = useState(false);
  const mudancas = useRef<number | undefined>(undefined);

  useEffect(() => {
    let vivo = true;
    let espera: ReturnType<typeof setTimeout>;
    async function olhar() {
      try {
        const c = await api.conta();
        if (!vivo) return;
        setConta(c);
        if (c.entrou) setEsperando(false);
        // Chegou cifra de outro Mac: a lista recarrega.
        if (mudancas.current !== undefined && c.mudancas !== mudancas.current) aoChegarDaConta();
        mudancas.current = c.mudancas;
      } catch {
        /* servidor reiniciando: tenta no próximo tique */
      }
      if (vivo) espera = setTimeout(olhar, esperando ? 2000 : 15000);
    }
    olhar();
    return () => {
      vivo = false;
      clearTimeout(espera);
    };
  }, [esperando, aoChegarDaConta]);

  if (!conta?.configurada) return null;

  if (!conta.entrou)
    return (
      <div className="border-t border-linha px-5 py-4 text-sm">
        <button
          onClick={async () => {
            setEsperando(true);
            await api.entrar().catch(() => setEsperando(false));
          }}
          className="rounded border border-linha bg-folha px-3 py-1.5 font-medium"
        >
          Entrar com o Google
        </button>
        <p className="mt-2 text-apagada">
          {esperando
            ? "Termine o login no navegador que abriu."
            : "Para salvar as cifras na sua conta e abrir no outro Mac."}
        </p>
      </div>
    );

  return (
    <div className="border-t border-linha px-5 py-4 text-sm">
      <p className="truncate font-medium" title={conta.email ?? ""}>
        {conta.email}
      </p>
      <p className={`mt-0.5 ${conta.erro ? "text-erro" : "text-apagada"}`} aria-live="polite">
        {conta.erro
          ? conta.erro
          : conta.pendentes
            ? `Enviando ${conta.pendentes} ${conta.pendentes === 1 ? "item" : "itens"} para a conta…`
            : "Tudo salvo na conta."}
      </p>
      <button
        onClick={async () => {
          if (!saindo) return setSaindo(true);
          await api.sair();
          setSaindo(false);
          setConta({ ...conta, entrou: false });
        }}
        onBlur={() => setSaindo(false)}
        className="mt-2 text-apagada underline underline-offset-4"
      >
        {saindo ? "Clique de novo para sair (as cifras ficam neste Mac)" : "Sair da conta"}
      </button>
    </div>
  );
}
