"""S-714: email_verificado/senha_definida legados em texto
("false"/" sim " de coluna antiga) liam True no ORM
(bool("false")): conta de senha NAO verificada entrava pelo
Google sem provar a senha atual (o vinculo P0.1 era pulado) e
excluir conta sem senha so digitando o e-mail era liberado
para quem nao era conta Google verificada; no sentido inverso,
senha_definida="false" bloqueava a exclusao legitima da conta
Google. S-679 saneou flags do reivindicar e S-653 a base —
email_verificado ficou cru no main e na LGPD.

Leitura pelo CAST p/ texto (padrao S-678): so afirmativo
explicito verifica; excluir sem senha exige verificado
afirmativo e senha_definida negativa explicita ou NULL
legado, nunca lixo.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s714-")
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(_tmp, "test.db")
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
os.environ["SUPABASE_URL"] = "https://fake.supabase.co"
os.environ["SUPABASE_ANON_KEY"] = "chave-falsa-de-teste"

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402
from app.database import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402

RESPOSTA = {}


class _Resp:
    status_code = 200

    def json(self):
        return RESPOSTA


def _google(email):
    RESPOSTA.clear()
    RESPOSTA.update({
        "email": email,
        "email_confirmed_at": "2026-12-30T12:00:00Z",
        "confirmed_at": "2026-12-30T12:00:00Z",
        "app_metadata": {"provider": "google"},
        "identities": [{"provider": "google"}],
        "user_metadata": {"full_name": "Pessoa S714"},
    })
    httpx.get = lambda *a, **k: _Resp()


def _registrar(c, email):
    r = c.post("/auth/registrar", json={
        "email": email, "senha": "senha-da-conta-714", "nome": "S714"})
    assert r.status_code == 200, r.text
    return r.json()["token"]


def _gravar(email, **colunas):
    with engine.begin() as conn:
        for coluna, valor in colunas.items():
            conn.execute(text(
                f"UPDATE users SET {coluna} = :v WHERE email = :e"),
                {"v": valor, "e": email})


def _existe(email):
    with SessionLocal() as db:
        return db.query(User).filter_by(email=email).first() is not None


def test_google_nao_pula_vinculo_com_verificado_false_texto():
    c = TestClient(app)
    _registrar(c, "vitima714@gmail.com")
    _gravar("vitima714@gmail.com", email_verificado="false")
    _google("vitima714@gmail.com")
    r = c.post("/auth/supabase-google", json={"access_token": "falso"})
    assert r.status_code == 409, r.text
    assert str(r.json()["detail"]).startswith("VINCULAR:"), r.text
    # com a senha atual vincula e entra na mesma conta
    r = c.post("/auth/supabase-google", json={
        "access_token": "falso", "senha_atual": "senha-da-conta-714"})
    assert r.status_code == 200, r.text


def test_google_entra_direto_com_verificado_sim_texto():
    c = TestClient(app)
    _registrar(c, "verificada714@gmail.com")
    _gravar("verificada714@gmail.com", email_verificado=" sim ")
    _google("verificada714@gmail.com")
    r = c.post("/auth/supabase-google", json={"access_token": "falso"})
    assert r.status_code == 200, r.text


def test_excluir_sem_senha_exige_verificado_afirmativo():
    c = TestClient(app)
    token = _registrar(c, "excluir714@gmail.com")
    _gravar("excluir714@gmail.com", email_verificado="false",
            senha_definida=None)
    r = c.post("/auth/minha-conta/excluir",
               json={"confirmacao": "EXCLUIR",
                     "email": "excluir714@gmail.com"},
               headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401, r.text
    assert _existe("excluir714@gmail.com")


def test_excluir_google_legado_texto_sem_senha_definida():
    c = TestClient(app)
    token = _registrar(c, "google714@gmail.com")
    _gravar("google714@gmail.com", email_verificado=" sim ",
            senha_definida="false")
    r = c.post("/auth/minha-conta/excluir",
               json={"confirmacao": "EXCLUIR",
                     "email": "google714@gmail.com"},
               headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200, r.text
    assert not _existe("google714@gmail.com")


if __name__ == "__main__":
    test_google_nao_pula_vinculo_com_verificado_false_texto()
    test_google_entra_direto_com_verificado_sim_texto()
    test_excluir_sem_senha_exige_verificado_afirmativo()
    test_excluir_google_legado_texto_sem_senha_definida()
    print("S-714 OK")
