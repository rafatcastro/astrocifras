# Conta Google e Firestore

## Por quê

O dono quer as cifras salvas no Firestore com login do Google: corrigir uma cifra num Mac e ver no outro, e não
perder nada se o disco morrer.

## Decisões

- **Login opcional** (escolha do dono): sem conta o app funciona só local, como antes. Entrando, tudo o que está na
  máquina sobe e o que está na conta desce.
- **O que sincroniza:** cifras (com as correções e o criado/editado), dedilhados prontos (a base; o áudio fica na
  máquina e é baixado de novo se faltar) e as preferências de cada música (tom e capotraste, que saíram do
  localStorage para o servidor).
- **Login no navegador do sistema:** o Google recusa OAuth dentro da webview. O app abre
  `http://localhost:<porta>/entrar?estado=<nonce>`, uma página do próprio servidor com o SDK do Firebase
  (`signInWithPopup` do Google, com o cliente OAuth que o Firebase cria ao ligar o provedor: nenhum cliente para
  criar à mão). A página devolve o idToken e o refreshToken ao servidor com o nonce (contra login forjado), e o
  servidor confere o token no Identity Toolkit (`accounts:lookup`) antes de aceitar.
- **Quem fala com o Firestore é o servidor**, pela REST com o idToken da pessoa (renovado pelo refreshToken no
  securetoken). As regras do Firestore só deixam cada um ler e gravar `usuarios/{uid}/**`.
- **Formato:** `usuarios/{uid}/{cifras|dedilhados|preferencias}/{video_id}` com `dados` (JSON em texto),
  `alterado_em` (relógio de quem mudou, para o conflito), `apagado` (lápide) e `servidor_em` (`REQUEST_TIME`,
  para a descida: o relógio de outra máquina pode estar atrasado e a marca dela se perderia).
- **Sincronização:** fila local (`nuvem_fila`) preenchida por toda gravação local; sobe e desce ao entrar, a cada
  minuto e logo depois de cada mudança. Conflito: vence o `alterado_em` maior.
- **Configuração:** `.env` na raiz (ignorado pelo git) com `FIREBASE_API_KEY`, `FIREBASE_PROJECT_ID`,
  `FIREBASE_AUTH_DOMAIN`, `FIREBASE_APP_ID`. Sem ele, o botão de entrar some.

## Fora

Login obrigatório, apagar a conta pela tela, mais de uma conta na mesma máquina (entrar com outra junta as cifras
da máquina nela).

## Projeto

Firebase `astrocifras-f3eb71` (isolado, só para o Astrocifras; Firestore em `southamerica-east1`, provedor Google
ligado). As regras moram em `firestore.rules` e sobem com `firebase deploy --only firestore:rules`.
