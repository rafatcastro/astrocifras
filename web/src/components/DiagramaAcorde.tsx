import { diagrama } from "../diagrama";

// Braço na vertical, como no Cifra Club: cordas de pé (Mi grave à esquerda), casas deitadas,
// bolinha com o número do dedo, X/O em cima e a pestana como uma barra.
const CORDA0 = 16;
const ENTRE_CORDAS = 12;
const TOPO = 30;
const ENTRE_CASAS = 16;
const CASAS = 5;

export function DiagramaAcorde({ nome }: { nome: string }) {
  const d = diagrama(nome);
  const largura = CORDA0 * 2 + ENTRE_CORDAS * 5;
  const altura = TOPO + ENTRE_CASAS * CASAS + 8;
  const x = (corda: number) => CORDA0 + corda * ENTRE_CORDAS;
  const y = (casa: number) => TOPO + (casa - d!.primeiraCasa + 0.5) * ENTRE_CASAS;

  return (
    <figure className="flex flex-col items-center">
      <figcaption className="font-cifra text-[15px] font-semibold text-caneta">{nome}</figcaption>
      {d ? (
        <svg
          width={largura}
          height={altura}
          viewBox={`0 0 ${largura} ${altura}`}
          role="img"
          aria-label={`${nome}: ${d.casas.map((c) => (c < 0 ? "x" : c)).join(" ")}`}
          className="text-tinta"
        >
          {d.primeiraCasa === 1 ? (
            <rect x={x(0) - 1} y={TOPO - 4} width={x(5) - x(0) + 2} height={4} fill="currentColor" />
          ) : (
            <text x={x(0) - 6} y={TOPO + ENTRE_CASAS * 0.5 + 4} fontSize="10" textAnchor="end" fill="currentColor">
              {d.primeiraCasa}ª
            </text>
          )}
          {Array.from({ length: CASAS + 1 }, (_, i) => (
            <line key={`c${i}`} x1={x(0)} x2={x(5)} y1={TOPO + i * ENTRE_CASAS} y2={TOPO + i * ENTRE_CASAS} stroke="currentColor" strokeWidth={1} />
          ))}
          {Array.from({ length: 6 }, (_, i) => (
            <line key={`s${i}`} x1={x(i)} x2={x(i)} y1={TOPO} y2={TOPO + CASAS * ENTRE_CASAS} stroke="currentColor" strokeWidth={1} />
          ))}
          {d.casas.map((c, i) =>
            c <= 0 ? (
              <text key={`m${i}`} x={x(i)} y={TOPO - 8} fontSize="10" textAnchor="middle" fill="currentColor">
                {c < 0 ? "×" : "○"}
              </text>
            ) : null,
          )}
          {d.pestana && (
            <rect
              x={x(d.pestana.de) - 5}
              y={y(d.pestana.casa) - 5}
              width={x(d.pestana.ate) - x(d.pestana.de) + 10}
              height={10}
              rx={5}
              className="fill-caneta"
            />
          )}
          {d.casas.map((c, i) => {
            if (c <= 0) return null;
            const naPestana = d.pestana && c === d.pestana.casa && i >= d.pestana.de && d.dedos[i] === 1;
            return (
              <g key={`d${i}`}>
                {!naPestana && <circle cx={x(i)} cy={y(c)} r={5.5} className="fill-caneta" />}
                {(!naPestana || i === d.pestana!.de) && d.dedos[i] > 0 && (
                  <text x={x(i)} y={y(c) + 3.5} fontSize="9" textAnchor="middle" fill="white" fontWeight={600}>
                    {d.dedos[i]}
                  </text>
                )}
              </g>
            );
          })}
        </svg>
      ) : (
        <p className="mt-2 w-20 text-center text-xs text-apagada">sem desenho</p>
      )}
    </figure>
  );
}
