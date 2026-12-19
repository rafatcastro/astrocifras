"""A página de login, aberta no navegador do sistema (o Google não deixa entrar dentro da janela do app).

Ela usa o SDK do Firebase (login do Google numa janelinha) e devolve os tokens ao servidor com o `estado` que o
app criou ao abrir a página: sem ele, outra página não consegue pôr a pessoa numa conta que não é a dela.
"""

from __future__ import annotations

import json

_SDK = "https://www.gstatic.com/firebasejs/10.14.1"

_MODELO = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Entrar no Astrocifras</title>
<style>
  :root { color-scheme: light; }
  body { margin: 0; min-height: 100vh; display: grid; place-items: center; background: #E9ECE6; color: #18211D;
         font: 16px/1.5 "IBM Plex Sans", -apple-system, system-ui, sans-serif; }
  main { width: min(420px, 90vw); }
  h1 { font: 600 28px/1.2 "Bricolage Grotesque", -apple-system, system-ui, sans-serif; margin: 0 0 8px; }
  p { color: #56615B; margin: 0 0 24px; }
  button { font: inherit; font-weight: 500; padding: 10px 18px; border-radius: 6px; border: 0; cursor: pointer;
           background: #18211D; color: #F4F6F2; }
  button:focus-visible { outline: 2px solid #2B45C4; outline-offset: 2px; }
  button:disabled { opacity: .5; cursor: default; }
  .erro { color: #B3261E; }
</style>
</head>
<body>
<main>
  <h1>Entrar no Astrocifras</h1>
  <p id="texto">Com a conta do Google, suas cifras, dedilhados e o tom de cada música ficam salvos e aparecem no outro Mac.</p>
  <button id="entrar">Entrar com o Google</button>
</main>
<script type="module">
  import { initializeApp } from "__SDK__/firebase-app.js";
  import { getAuth, GoogleAuthProvider, signInWithPopup } from "__SDK__/firebase-auth.js";

  const config = __CONFIG__;
  const estado = new URLSearchParams(location.search).get("estado") || "";
  const auth = getAuth(initializeApp(config));
  const botao = document.getElementById("entrar");
  const texto = document.getElementById("texto");

  function mostrar(msg, erro) {
    texto.textContent = msg;
    texto.className = erro ? "erro" : "";
  }

  botao.addEventListener("click", async () => {
    botao.disabled = true;
    try {
      const { user } = await signInWithPopup(auth, new GoogleAuthProvider());
      const r = await fetch("/api/conta/sessao", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ estado, id_token: await user.getIdToken(), refresh_token: user.refreshToken }),
      });
      if (!r.ok) {
        const corpo = await r.json().catch(() => ({}));
        throw new Error(corpo.detail || "O app não aceitou o login.");
      }
      botao.hidden = true;
      mostrar(`Pronto, ${user.email}. Pode fechar esta aba e voltar ao Astrocifras.`);
      setTimeout(() => window.close(), 1500);
    } catch (e) {
      botao.disabled = false;
      const fechou = e && (e.code === "auth/popup-closed-by-user" || e.code === "auth/cancelled-popup-request");
      mostrar(fechou ? "A janela do Google foi fechada antes de terminar. Tente de novo." : `Não deu para entrar: ${e.message || e}`, !fechou);
    }
  });
</script>
</body>
</html>
"""


def pagina_entrar(config: dict) -> str:
    # `</` escapado: um valor da configuração não fecha a tag <script>.
    dados = json.dumps(config).replace("</", "<\\/")
    return _MODELO.replace("__SDK__", _SDK).replace("__CONFIG__", dados)
