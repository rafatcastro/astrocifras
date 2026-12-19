"""Uso pelo terminal: astrocifras <link>"""

import sys
import time

from .alinhar import cifra_em_texto
from .pipeline import rodar


def main() -> None:
    if len(sys.argv) < 2:
        print("uso: astrocifras <link do YouTube>", file=sys.stderr)
        sys.exit(2)
    inicio = time.time()

    def avisar(etapa: str) -> None:
        print(f"[{time.time() - inicio:5.0f}s] {etapa}…", file=sys.stderr, flush=True)

    cifra = rodar(sys.argv[1], avisar)
    print(cifra_em_texto(cifra))
    print(f"pronto em {time.time() - inicio:.0f}s", file=sys.stderr)


if __name__ == "__main__":
    main()
