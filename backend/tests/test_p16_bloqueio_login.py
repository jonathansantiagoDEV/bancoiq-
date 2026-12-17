"""P1.6 — bloqueio de login derruba o dono atrás do proxy do Render.

Reproduz: o login usava request.client.host (IP do proxy, igual para
todo mundo) na chave e-mail|IP. Um atacante errando a senha do dono
8 vezes bloqueava o dono junto, de qualquer lugar. E o vínculo Google
(senha atual, P0.1) não tinha limite nenhum.

Simula o Render: X-Forwarded-For chega com o que o cliente mandou na
frente e o IP real acrescentado pelo proxy NO FIM da cadeia.
Roda direto: python tests/test_p16_bloqueio_login.py. Só dados falsos.
"""
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-p16-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["SUPABASE_URL"] = "https://fake.supabase.co"
os.environ["SUPABASE_ANON_KEY"] = "chave-falsa-de-teste"

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import event  # noqa: E402

from app.database import engine  # noqa: E402
from app.main import app  # noqa: E402
from app.services import auth as auth_svc  # noqa: E402


@event.listens_for(engine, "connect")
def _fk_on(dbapi_conn, _rec):  # Postgres valida FK; SQLite precisa disto
    dbapi_conn.execute("PRAGMA foreign_keys=ON")


RESPOSTA_SUPABASE = {}


class _Resp:
    status_code = 200

    def json(self):
        return RESPOSTA_SUPABASE


def _google(email):
    RESPOSTA_SUPABASE.clear()
    RESPOSTA_SUPABASE.update({
        "email": email,
        "email_confirmed_at": "2026-12-17T12:00:00Z",
        "confirmed_at": "2026-12-17T12:00:00Z",
        "app_metadata": {"provider": "google"},
        "identities": [{"provider": "google"}],
        "user_metadata": {"full_name": "Pessoa Teste"},
    })
    httpx.get = lambda *a, **k: _Resp()


def _xff(ip_real, forjado=None):
    """Header como chega atrás do Render: forjado na frente, real no fim."""
    valor = f"{forjado}, {ip_real}" if forjado else ip_real
    return {"X-Forwarded-For": valor}


def main():
    c = TestClient(app)
    ip_atacante, ip_dono = "1.2.3.4", "5.6.7.8"

    r = c.post("/auth/registrar", json={"email": "dono@teste.com",
                                        "senha": "senha-certa-123", "nome": "Dono"})
    assert r.status_code == 200, r.text

    # 1) Atacante erra 8x forjando o começo do X-Forwarded-For a cada vez:
    #    o IP que manda é o último (acrescentado pelo proxy), então a
    #    forja não escapa do limite conta+IP.
    for i in range(8):
        r = c.post("/auth/entrar",
                   json={"email": "dono@teste.com", "senha": "chute-errado"},
                   headers=_xff(ip_atacante, forjado=f"9.9.9.{i}"))
        assert r.status_code == 401, (i, r.status_code, r.text)
    r = c.post("/auth/entrar",
               json={"email": "dono@teste.com", "senha": "chute-errado"},
               headers=_xff(ip_atacante, forjado="8.8.8.8"))
    assert r.status_code == 429, f"FORJA ESCAPOU: {r.status_code} {r.text}"

    # 2) O dono, de outro IP real e com a senha certa, NÃO fica trancado.
    r = c.post("/auth/entrar",
               json={"email": "dono@teste.com", "senha": "senha-certa-123"},
               headers=_xff(ip_dono))
    assert r.status_code == 200, \
        f"DONO TRANCADO pelo ataque: {r.status_code} {r.text}"

    # 3) Uso normal: poucos erros não bloqueiam e o acerto zera o contador
    #    (depois do acerto cabem 8 erros novos antes de bloquear o par).
    for _ in range(3):
        r = c.post("/auth/entrar",
                   json={"email": "dono@teste.com", "senha": "errei-de-novo"},
                   headers=_xff(ip_dono))
        assert r.status_code == 401, r.text
    r = c.post("/auth/entrar",
               json={"email": "dono@teste.com", "senha": "senha-certa-123"},
               headers=_xff(ip_dono))
    assert r.status_code == 200, r.text
    for i in range(8):
        r = c.post("/auth/entrar",
                   json={"email": "dono@teste.com", "senha": "errei-de-novo"},
                   headers=_xff(ip_dono))
        assert r.status_code == 401, (i, r.status_code, r.text)
    r = c.post("/auth/entrar",
               json={"email": "dono@teste.com", "senha": "senha-certa-123"},
               headers=_xff(ip_dono))
    assert r.status_code == 429, f"par conta+IP não bloqueou: {r.status_code}"

    # 4) Vínculo Google (P0.1) no mesmo freio: senha atual errada repetida
    #    bloqueia o IP do atacante, sem trancar o dono de outro IP.
    r = c.post("/auth/registrar", json={"email": "vitima@teste.com",
                                        "senha": "senha-da-vitima", "nome": "V"})
    assert r.status_code == 200, r.text
    _google("vitima@teste.com")
    # Sem senha atual é só o pedido de vínculo (409), não conta como falha.
    for _ in range(3):
        r = c.post("/auth/supabase-google", json={"access_token": "token-falso"},
                   headers=_xff(ip_atacante))
        assert r.status_code == 409, r.text
    for i in range(8):
        r = c.post("/auth/supabase-google",
                   json={"access_token": "token-falso", "senha_atual": "chute"},
                   headers=_xff(ip_atacante, forjado=f"7.7.7.{i}"))
        assert r.status_code == 409, (i, r.status_code, r.text)
    r = c.post("/auth/supabase-google",
               json={"access_token": "token-falso", "senha_atual": "chute"},
               headers=_xff(ip_atacante))
    assert r.status_code == 429, f"VÍNCULO SEM FREIO: {r.status_code} {r.text}"
    r = c.post("/auth/supabase-google",
               json={"access_token": "token-falso",
                     "senha_atual": "senha-da-vitima"},
               headers=_xff(ip_dono))
    assert r.status_code == 200, f"dono não vinculou: {r.status_code} {r.text}"

    # 5) Força bruta distribuída (muitos IPs, poucos erros cada) bate no
    #    teto da CONTA: 30 falhas/10min e pausa temporária — que EXPIRA
    #    com a janela, não é tranca indefinida.
    r = c.post("/auth/registrar", json={"email": "alvo@teste.com",
                                        "senha": "senha-do-alvo-1", "nome": "A"})
    assert r.status_code == 200, r.text
    for ip in range(6):
        for _ in range(5):
            r = c.post("/auth/entrar",
                       json={"email": "alvo@teste.com", "senha": "chute"},
                       headers=_xff(f"2.2.2.{ip}"))
            assert r.status_code == 401, (ip, r.status_code, r.text)
    r = c.post("/auth/entrar",
               json={"email": "alvo@teste.com", "senha": "senha-do-alvo-1"},
               headers=_xff(ip_dono))
    assert r.status_code == 429, f"teto da conta não agiu: {r.status_code}"
    # Janela passa (relógio adiantado no estado em memória): dono entra.
    for chave in list(auth_svc._falhas):
        auth_svc._falhas[chave] = [t - 601 for t in auth_svc._falhas[chave]]
    r = c.post("/auth/entrar",
               json={"email": "alvo@teste.com", "senha": "senha-do-alvo-1"},
               headers=_xff(ip_dono))
    assert r.status_code == 200, f"bloqueio não expirou: {r.status_code} {r.text}"

    # 6) Spraying: um IP chutando muitas contas bate no teto do IP,
    #    sem bloquear quem vem de outro IP.
    ip_spray = "3.3.3.3"
    for i in range(30):
        r = c.post("/auth/entrar",
                   json={"email": f"ninguem{i}@teste.com", "senha": "chute"},
                   headers=_xff(ip_spray))
        assert r.status_code == 401, (i, r.status_code, r.text)
    r = c.post("/auth/entrar",
               json={"email": "outro@teste.com", "senha": "chute"},
               headers=_xff(ip_spray))
    assert r.status_code == 429, f"spraying sem freio: {r.status_code}"
    r = c.post("/auth/entrar",
               json={"email": "outro@teste.com", "senha": "chute"},
               headers=_xff(ip_dono))
    assert r.status_code == 401, r.text

    print("P1.6 OK: forja de XFF não escapa, dono de outro IP não tranca, "
          "vínculo Google no freio, teto da conta expira, spraying barrado, "
          "acerto zera contador")


if __name__ == "__main__":
    main()
