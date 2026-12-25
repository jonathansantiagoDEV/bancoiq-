"""S-219 (nova varredura, mesma classe S-157/S-211): metadados do
Supabase com campo nao-texto viravam repr gravado na conta.

user_metadata.full_name em lista/dict/bool/numero passava por
str(...) e era SALVO como nome da pessoa ("['Pessoa']", "True",
"123"); full_name nao-texto tambem escondia o name legitimo atras
dele. provider nao-texto idem (repr nunca casa "google", mas campo
fora do tipo conta como ausente, padrao S-157). Correcao: so texto
conta; nome = full_name texto, senao name texto, senao vazio.
Legitimo inalterado.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s219-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["SUPABASE_URL"] = "https://fake.supabase.co"
os.environ["SUPABASE_ANON_KEY"] = "chave-falsa-de-teste"

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


class _Resp:
    status_code = 200

    def __init__(self, payload):
        self._payload = payload

    def json(self):
        return self._payload


def _info(email, meta, provider="google", identities=None):
    return {"email": email,
            "email_confirmed_at": "2026-12-17T12:00:00Z",
            "app_metadata": {"provider": provider},
            "identities": identities if identities is not None
            else [{"provider": "google"}],
            "user_metadata": meta}


def _entrar(c, info):
    httpx.get = lambda *a, **k: _Resp(info)
    return c.post("/auth/supabase-google", json={"access_token": "t"})


def test_nome_nao_texto_nao_vira_repr_gravado():
    c = TestClient(app, raise_server_exceptions=False)
    casos = [
        ("lista@gmail.com", {"full_name": ["Pessoa Lista"]}, ""),
        ("dict@gmail.com", {"full_name": {"nome": "Pessoa"}}, ""),
        ("bool@gmail.com", {"full_name": True}, ""),
        ("numero@gmail.com", {"full_name": 123}, ""),
        # full_name fora do tipo nao esconde o name legitimo
        ("reserva@gmail.com",
         {"full_name": ["x"], "name": "Nome Reserva"}, "Nome Reserva"),
        # legitimo inalterado
        ("ok@gmail.com", {"full_name": "Pessoa Teste"}, "Pessoa Teste"),
    ]
    for email, meta, esperado in casos:
        r = _entrar(c, _info(email, meta))
        assert r.status_code == 200, (email, r.status_code, r.text)
        nome = r.json()["usuario"]["nome"]
        assert nome == esperado, (email, nome, esperado)


def test_provider_nao_texto_conta_como_ausente():
    c = TestClient(app, raise_server_exceptions=False)
    # provider em lista nao e "google" texto: recusa normal 401,
    # sem repr casando nem 500; identities legitima ainda vale
    r = _entrar(c, _info("semprov@gmail.com", {"full_name": "P"},
                         provider=["google"], identities=[]))
    assert r.status_code == 401, (r.status_code, r.text)
    r = _entrar(c, _info("comident@gmail.com", {"full_name": "P"},
                         provider=["google"]))
    assert r.status_code == 200, (r.status_code, r.text)
