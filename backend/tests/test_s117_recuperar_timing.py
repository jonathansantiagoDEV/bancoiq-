"""S-117 (medio M2): timing de /auth/recuperar-senha.

A resposta era generica, mas so esperava o SMTP (timeout 20s)
quando o e-mail tinha conta: sem conta respondia na hora.
Enumeracao de contas pelo relogio. Correcao: envio em segundo
plano; a resposta nao espera o SMTP em nenhum dos casos, e o
e-mail continua sendo enviado para quem tem conta.
"""
import os
import sys
import tempfile
import time
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s117-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402
from app.services import auth as auth_svc  # noqa: E402

client = TestClient(app, raise_server_exceptions=False)


def test_s117_resposta_nao_espera_smtp_nem_revela_conta():
    email = f"s117-{uuid.uuid4().hex[:8]}@exemplo.com"
    db = SessionLocal()
    try:
        db.add(User(email=email, name="S117",
                    password_hash=auth_svc.hash_senha("senha-de-teste-123")))
        db.commit()
    finally:
        db.close()

    enviados = []

    def smtp_lento(user_ou_email, token):
        time.sleep(2)
        enviados.append(getattr(user_ou_email, "email", user_ou_email))
        return True

    orig_cfg = auth_svc.email_configurado
    orig_enviar = auth_svc.enviar_email_reset
    auth_svc.email_configurado = lambda: True
    auth_svc.enviar_email_reset = smtp_lento
    try:
        t0 = time.monotonic()
        r_com = client.post("/auth/recuperar-senha", json={"email": email})
        dt_com = time.monotonic() - t0
        t0 = time.monotonic()
        r_sem = client.post("/auth/recuperar-senha",
                            json={"email": "ninguem-s117@exemplo.com"})
        dt_sem = time.monotonic() - t0
    finally:
        auth_svc.email_configurado = orig_cfg
        auth_svc.enviar_email_reset = orig_enviar

    assert r_com.status_code == 200 and r_sem.status_code == 200
    assert r_com.json() == r_sem.json()
    # Nenhum dos dois espera o SMTP de 2s.
    assert dt_com < 1.0, f"com conta esperou {dt_com:.2f}s (timing revela conta)"
    assert dt_sem < 1.0, f"sem conta esperou {dt_sem:.2f}s"
    # O envio acontece em segundo plano para quem tem conta.
    limite = time.monotonic() + 5
    while not enviados and time.monotonic() < limite:
        time.sleep(0.1)
    assert enviados == [email]
