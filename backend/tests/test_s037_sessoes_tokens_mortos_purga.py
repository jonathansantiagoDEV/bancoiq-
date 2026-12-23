"""S-037: sessoes expiradas e tokens de reset mortos sem purga.

AuthSession vencida so era apagada se o MESMO token voltasse a ser
apresentado (usuario_do_token); quem nunca volta deixava a linha para
sempre. PasswordResetToken usado ou vencido nunca era apagado: cada
pedido de recuperacao deixava uma linha morta eterna. Correcao: purga
oportunista das linhas ja invalidas ao criar sessao/token novo.
Sessao valida e token de reset vigente nao sao tocados.
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s037-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from app import main  # noqa: E402,F401  (cria as tabelas no sqlite de teste)
from app.database import SessionLocal  # noqa: E402
from app.models import AuthSession, PasswordResetToken, User  # noqa: E402
from app.services import auth  # noqa: E402


def main_teste():
    agora = datetime.utcnow()
    db = SessionLocal()
    u1 = User(email="a@teste.local", password_hash="x")
    u2 = User(email="b@teste.local", password_hash="x")
    db.add_all([u1, u2])
    db.commit()
    # sessoes: vencida de outro usuario + valida de outro usuario
    db.add_all([
        AuthSession(user_id=u2.id, token_hash="vencida",
                    expires_at=agora - timedelta(days=1)),
        AuthSession(user_id=u2.id, token_hash="valida",
                    expires_at=agora + timedelta(days=1)),
    ])
    # tokens de reset: usado, vencido sem uso, vigente de outro usuario
    db.add_all([
        PasswordResetToken(user_id=u1.id, token_hash="usado",
                           expires_at=agora + timedelta(minutes=30),
                           used_at=agora),
        PasswordResetToken(user_id=u2.id, token_hash="vencido",
                           expires_at=agora - timedelta(minutes=1)),
        PasswordResetToken(user_id=u2.id, token_hash="vigente",
                           expires_at=agora + timedelta(minutes=30)),
    ])
    db.commit()

    auth.criar_sessao(db, u1)
    hashes = {s.token_hash for s in db.query(AuthSession).all()}
    assert "vencida" not in hashes, "sessao vencida de outro usuario ficou"
    assert "valida" in hashes, "sessao valida foi apagada"

    auth.criar_token_reset(db, u1)
    hashes = {t.token_hash for t in db.query(PasswordResetToken).all()}
    assert "usado" not in hashes, "token de reset usado ficou"
    assert "vencido" not in hashes, "token de reset vencido ficou"
    assert "vigente" in hashes, "token vigente de outro usuario foi apagado"
    db.close()
    print("OK S-037 purga de sessoes/tokens mortos")


if __name__ == "__main__":
    main_teste()
