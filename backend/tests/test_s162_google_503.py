"""S-162 — token Google invalido respondia 503 ao vivo (esperado 401).

Sonda 2026-12-24: POST /auth/supabase-google com token falso -> 503
rapido, site/health 200. SUPABASE_URL/ANON_KEY iam crus do env para o
httpx: URL sem https://, com aspas/espaco ou sufixo /auth/v1 levanta
excecao (ou volta 200 nao-JSON) e tudo vira 503 generico, mesmo com
token apenas invalido. Alem disso, 5xx do Supabase virava 401
"invalido" (queda externa nao e token invalido).

Correcao: normalizar base/chave antes da chamada, mapear 401/403 ->
401 e qualquer outro nao-200 -> 503.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s162-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
# Env real achado no bundle 2026-12-24: "ttps://..." sem o h,
# com aspas,
# espaco e sufixo /auth/v1; chave com espaco/quebra nas pontas.
os.environ["SUPABASE_URL"] = ' "ttps://fake.supabase.co/auth/v1/" '
os.environ["SUPABASE_ANON_KEY"] = " chave-falsa-\nde-teste\n"

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

CHAMADAS = []
STATUS = {"codigo": 401}


class _Resp:
    @property
    def status_code(self):
        return STATUS["codigo"]

    def json(self):
        return {"email": "pessoa@gmail.com",
                "email_confirmed_at": "2026-12-17T12:00:00Z",
                "app_metadata": {"provider": "google"},
                "identities": [{"provider": "google"}],
                "user_metadata": {"full_name": "Pessoa Teste"}}


def _get_falso(url, headers=None, timeout=None):
    CHAMADAS.append((url, dict(headers or {})))
    # httpx de verdade levanta sem scheme; aqui simulamos o contrato:
    # se a URL nao vier normalizada, a chamada "externa" quebra.
    if not url.startswith("https://"):
        raise httpx.UnsupportedProtocol("sem scheme")
    return _Resp()


httpx.get = _get_falso


def main():
    c = TestClient(app)

    # 1) Token invalido com env colado "humano": Supabase diz 401,
    #    a API tem que dizer 401 (nao 503), chamando a URL certa.
    STATUS["codigo"] = 401
    r = c.post("/auth/supabase-google", json={"access_token": "token-falso"})
    assert r.status_code == 401, f"esperado 401, veio {r.status_code}: {r.text}"
    url, headers = CHAMADAS[-1]
    assert url == "https://fake.supabase.co/auth/v1/user", url
    assert headers.get("apikey") == "chave-falsa-de-teste", headers

    # 2) Supabase fora do ar (5xx): 503 honesto, nao "token invalido".
    STATUS["codigo"] = 502
    r = c.post("/auth/supabase-google", json={"access_token": "token-falso"})
    assert r.status_code == 503, f"esperado 503, veio {r.status_code}: {r.text}"

    # 3) URL errada no env (404 do host): problema de config/servidor,
    #    nao do token da pessoa -> 503.
    STATUS["codigo"] = 404
    r = c.post("/auth/supabase-google", json={"access_token": "token-falso"})
    assert r.status_code == 503, f"esperado 503, veio {r.status_code}: {r.text}"

    # 4) Caminho feliz segue entrando (conta nova verificada).
    STATUS["codigo"] = 200
    r = c.post("/auth/supabase-google", json={"access_token": "token-falso"})
    assert r.status_code == 200, r.text
    assert r.json()["usuario"]["email"] == "pessoa@gmail.com", r.text

    print("S-162 OK: env normalizado, 401->401, 5xx/404->503, login ok")


if __name__ == "__main__":
    main()
