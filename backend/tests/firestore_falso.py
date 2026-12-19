"""Um Firebase em memória para os testes: lookup, refresh, commit e runQuery do jeito que a REST responde."""

import itertools
import json
from urllib.parse import urlparse


class FirebaseFalso:
    def __init__(self):
        self.docs: dict[str, dict] = {}  # caminho completo → fields
        self.relogio = itertools.count(1)
        self.tokens_validos = {"tok-1": ("u1", "eu@x.com")}
        self.pedidos = []

    def __call__(self, metodo, url, corpo, cabecalhos):
        self.pedidos.append((metodo, url))
        u = urlparse(url)
        if "accounts:lookup" in u.path:
            dono = self.tokens_validos.get(corpo["idToken"])
            if not dono:
                return 400, {"error": {"message": "INVALID_ID_TOKEN"}}
            return 200, {"users": [{"localId": dono[0], "email": dono[1], "displayName": "Eu"}]}
        if u.netloc == "securetoken.googleapis.com":
            return 200, {"id_token": "tok-1", "refresh_token": corpo["refresh_token"], "expires_in": "3600"}
        token = cabecalhos.get("Authorization", "").removeprefix("Bearer ")
        if token not in self.tokens_validos:
            return 401, {"error": {"message": "unauthenticated"}}
        uid = self.tokens_validos[token][0]
        if u.path.endswith(":commit"):
            for w in corpo["writes"]:
                nome = w["update"]["name"]
                assert f"/usuarios/{uid}/" in nome  # as regras: cada um só no seu
                campos = dict(w["update"]["fields"])
                campos["servidor_em"] = {"timestampValue": f"2026-12-19T00:00:{next(self.relogio):06d}Z"}
                self.docs[nome] = campos
            return 200, {"writeResults": []}
        if u.path.endswith(":runQuery"):
            pai = u.path.removeprefix("/v1/").removesuffix(":runQuery")
            q = corpo["structuredQuery"]
            col = q["from"][0]["collectionId"]
            marca = q.get("where", {}).get("fieldFilter", {}).get("value", {}).get("timestampValue", "")
            achados = sorted(
                ((n, f) for n, f in self.docs.items()
                 if n.startswith(f"{pai}/{col}/") and f["servidor_em"]["timestampValue"] > marca),
                key=lambda x: x[1]["servidor_em"]["timestampValue"],
            )[: q.get("limit", 1000)]
            if not achados:
                return 200, [{"readTime": "x"}]
            return 200, [{"document": {"name": n, "fields": f}} for n, f in achados]
        return 404, {"error": {"message": f"rota falsa desconhecida {url}"}}
