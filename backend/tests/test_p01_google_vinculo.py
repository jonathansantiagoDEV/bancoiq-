"""P0.1 — sequestro de conta pelo login com Google.

Reproduz: estranho registra vitima@gmail.com com a senha dele; a vítima
entra pelo Google (e-mail confirmado) e NÃO pode cair na conta sem provar
a senha atual uma vez. Roda com: python -m pytest tests/test_p01_google_vinculo.py
(ou direto: python tests/test_p01_google_vinculo.py). Só dados falsos.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-p01-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["SUPABASE_URL"] = "https://fake.supabase.co"
os.environ["SUPABASE_ANON_KEY"] = "chave-falsa-de-teste"

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import event  # noqa: E402

from app.database import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402


@event.listens_for(engine, "connect")
def _fk_on(dbapi_conn, _rec):  # Postgres valida FK; SQLite precisa disto
    dbapi_conn.execute("PRAGMA foreign_keys=ON")


RESPOSTA_SUPABASE = {}


class _Resp:
    status_code = 200

    def json(self):
        return RESPOSTA_SUPABASE


def _google(email, provider="google", confirmado=True):
    RESPOSTA_SUPABASE.clear()
    RESPOSTA_SUPABASE.update({
        "email": email,
        "email_confirmed_at": "2026-12-17T12:00:00Z" if confirmado else None,
        "confirmed_at": "2026-12-17T12:00:00Z" if confirmado else None,
        "app_metadata": {"provider": provider},
        "identities": [{"provider": provider}],
        "user_metadata": {"full_name": "Pessoa Teste"},
    })
    httpx.get = lambda *a, **k: _Resp()


def _user(email):
    with SessionLocal() as db:
        u = db.query(User).filter_by(email=email).first()
        return (u.id, getattr(u, "email_verificado", None)) if u else None


def main():
    c = TestClient(app)

    # 1) Estranho registra o e-mail da vítima com a senha DELE.
    r = c.post("/auth/registrar", json={"email": "vitima@gmail.com",
                                        "senha": "senha-do-estranho", "nome": "Estranho"})
    assert r.status_code == 200, r.text
    id_conta = r.json()["usuario"]["id"]

    # 2) Vítima entra pelo Google confirmado: NÃO pode entrar sem a senha atual.
    _google("vitima@gmail.com")
    r = c.post("/auth/supabase-google", json={"access_token": "token-falso"})
    assert r.status_code == 409 and str(r.json()["detail"]).startswith("VINCULAR:"), \
        f"SEQUESTRO: Google entrou sem senha ({r.status_code}: {r.text})"
    # Conta criada por senha nasce NÃO verificada.
    assert _user("vitima@gmail.com") == (id_conta, False), _user("vitima@gmail.com")

    # 3) Senha atual errada também não vincula.
    r = c.post("/auth/supabase-google",
               json={"access_token": "token-falso", "senha_atual": "senha-errada"})
    assert r.status_code == 409, r.text
    assert _user("vitima@gmail.com") == (id_conta, False)

    # 4) Senha certa vincula: mesma conta, marcada verificada.
    r = c.post("/auth/supabase-google",
               json={"access_token": "token-falso", "senha_atual": "senha-do-estranho"})
    assert r.status_code == 200, r.text
    assert r.json()["usuario"]["id"] == id_conta
    assert _user("vitima@gmail.com") == (id_conta, True)

    # 5) Depois de vinculada, Google entra direto (sem senha).
    r = c.post("/auth/supabase-google", json={"access_token": "token-falso"})
    assert r.status_code == 200, r.text

    # 6) Provider que não é Google é recusado, mesmo com e-mail confirmado.
    _google("outra@gmail.com", provider="email")
    r = c.post("/auth/supabase-google", json={"access_token": "token-falso"})
    assert r.status_code == 401, r.text
    assert _user("outra@gmail.com") is None

    # 7) E-mail não confirmado no Supabase é recusado.
    _google("semconfirmar@gmail.com", confirmado=False)
    r = c.post("/auth/supabase-google", json={"access_token": "token-falso"})
    assert r.status_code == 401, r.text
    assert _user("semconfirmar@gmail.com") is None

    # 8) Conta nova pelo Google nasce verificada e reentra direto.
    _google("nova@gmail.com")
    r = c.post("/auth/supabase-google", json={"access_token": "token-falso"})
    assert r.status_code == 200, r.text
    assert _user("nova@gmail.com") == (r.json()["usuario"]["id"], True)
    r = c.post("/auth/supabase-google", json={"access_token": "token-falso"})
    assert r.status_code == 200, r.text

    print("P0.1 OK: sequestro barrado, vínculo com senha, provider/confirmação exigidos")


if __name__ == "__main__":
    main()
