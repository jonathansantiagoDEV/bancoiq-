"""S-220 (nova varredura, mesma classe S-157/S-219): campo de
confirmacao de e-mail fora do tipo contava como confirmado.

email_confirmed_at/confirmed_at em lista/dict/bool/numero sao
truthy em Python e passavam na exigencia P0.1 de e-mail
confirmado no login Google, sem nenhum carimbo de texto.
Correcao: so texto nao-vazio conta como confirmacao; campo
fora do tipo conta como ausente (padrao S-157). Legitimo
inalterado.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s220-")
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


def _info(email, confirmado):
    return {"email": email,
            "email_confirmed_at": confirmado,
            "app_metadata": {"provider": "google"},
            "identities": [{"provider": "google"}],
            "user_metadata": {"full_name": "Pessoa Teste"}}


def _entrar(c, info):
    httpx.get = lambda *a, **k: _Resp(info)
    return c.post("/auth/supabase-google", json={"access_token": "t"})


def test_confirmado_nao_texto_nao_conta():
    c = TestClient(app, raise_server_exceptions=False)
    for email, valor in [
            ("lista@gmail.com", ["2026-12-17T12:00:00Z"]),
            ("dict@gmail.com", {"em": "2026-12-17"}),
            ("bool@gmail.com", True),
            ("numero@gmail.com", 1766016000)]:
        r = _entrar(c, _info(email, valor))
        assert r.status_code == 401, (email, r.status_code, r.text)


def test_confirmado_texto_legitimo_inalterado():
    c = TestClient(app, raise_server_exceptions=False)
    r = _entrar(c, _info("ok@gmail.com", "2026-12-17T12:00:00Z"))
    assert r.status_code == 200, (r.status_code, r.text)
