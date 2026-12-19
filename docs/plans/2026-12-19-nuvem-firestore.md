# Conta Google e Firestore: plano

Desenho: `docs/specs/2026-12-19-nuvem-firestore-design.md`.

1. **Banco** (`banco.py`): tabelas `preferencias`, `nuvem_fila`, `lapides` e `config`; toda gravação local entra na
   fila; `documento()` monta o que sobe; `aplicar_remoto()` aplica o que desce se for mais novo. Testes em
   `tests/test_banco_nuvem.py`.
2. **Nuvem** (`nuvem.py`): confere o login (`accounts:lookup`), renova o token (securetoken), sobe por `:commit` com
   `servidor_em = REQUEST_TIME`, desce por `runQuery` acima da última marca, roda a cada minuto e logo depois de cada
   gravação. Testes com um Firebase falso em memória (`tests/firestore_falso.py`, `tests/test_nuvem.py`), incluindo
   duas máquinas na mesma conta.
3. **Rotas** (`server.py`): `/api/conta` (estado), `/api/conta/entrar` (abre `localhost:<porta>/entrar?estado=` no
   navegador), `/entrar` (página com o SDK do Firebase, `pagina_entrar.py`), `/api/conta/sessao` (só com o estado
   certo, uma vez), `/api/conta/sair`, `/api/preferencias/{id}`. A guarda passa a recusar POST com Origin de fora.
4. **Tela**: `Conta.tsx` no pé da lista de músicas; tom e capo vão ao servidor (`VisaoCifra.tsx`), trazendo o que
   estava no localStorage na primeira vez.
5. **Firebase**: projeto criado pelo `firebase` CLI, Firestore com `firestore.rules`, provedor Google ligado no
   console; a configuração web vai para o `.env` (ignorado pelo git).
6. `pnpm build`, conferir o login de verdade, commit numa branch e push.
