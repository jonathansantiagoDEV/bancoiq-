"""S-040: login Google sem teto por IP.

POST /auth/supabase-google nao tinha limite nenhum: cada chamada,
mesmo com token invalido, forcava um GET externo ao Supabase
(timeout de 15s prendendo a thread) e token valido repetido criava
uma AuthSession nova a cada vez, sem limite. Conta nova por esse
caminho tambem nao passava pelo teto de cadastro por IP (S-019).
Correcao: teto por hora pelo IP real (entrar_google em
_LIMITES_USO), cobrado depois do 501 de nao configurado e ANTES da
chamada externa; outro IP tem cota propria.
"""
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s040-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.config import settings  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import AuthSession, User  # noqa: E402

client = TestClient(app)


class _Resp:
    status_code = 200

    def __init__(self, email):
        self._email = email

    def json(self):
        return {"email": self._email,
                "email_confirmed_at": "2026-12-23T00:00:00Z",
                "app_metadata": {"provider": "google"},
                "identities": [{"provider": "google"}],
                "user_metadata": {"full_name": "Teste S040"}}


def test_teto_entrar_google_por_ip():
    run = uuid.uuid4().hex[:8]
    email = f"s040{run}@exemplo.com"
    chamadas = []

    def _get_falso(url, headers=None, timeout=None):
        chamadas.append(url)
        return _Resp(email)

    assert main._LIMITES_USO["entrar_google"] == 60
    main._LIMITES_USO["entrar_google"] = 2
    settings.supabase_url = "https://supabase.exemplo"
    settings.supabase_anon_key = "anon-teste"
    httpx_get_original = httpx.get
    httpx.get = _get_falso
    try:
        cab = {"x-forwarded-for": "1.2.3.4, 9.9.9.40"}
        for _ in range(2):
            r = client.post("/auth/supabase-google",
                            json={"access_token": "token-teste"},
                            headers=cab)
            assert r.status_code == 200, (r.status_code, r.text)
        assert len(chamadas) == 2
        # terceira chamada do mesmo IP: 429 ANTES de ir ao Supabase,
        # sem criar sessao nova
        r = client.post("/auth/supabase-google",
                        json={"access_token": "token-teste"}, headers=cab)
        assert r.status_code == 429, (r.status_code, r.text)
        assert len(chamadas) == 2
        db = SessionLocal()
        try:
            user = db.query(User).filter_by(email=email).one()
            n_sessoes = db.query(AuthSession).filter_by(
                user_id=user.id).count()
        finally:
            db.close()
        assert n_sessoes == 2, n_sessoes
        # outro IP tem cota propria e entra normal
        r = client.post("/auth/supabase-google",
                        json={"access_token": "token-teste"},
                        headers={"x-forwarded-for": "1.2.3.4, 9.9.9.41"})
        assert r.status_code == 200, (r.status_code, r.text)
        assert len(chamadas) == 3
    finally:
        httpx.get = httpx_get_original
        settings.supabase_url = ""
        settings.supabase_anon_key = ""
        main._LIMITES_USO["entrar_google"] = 60
