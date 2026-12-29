"""S-431: sessao de login com expires_at aware (Postgres
timestamptz, classe S-387/S-428) ou NULL legado derrubava
usuario_do_token com TypeError -- ou seja, toda rota autenticada
daquela conta respondia 500.

Aware normaliza para UTC ingenuo antes de comparar. NULL e sem
validade provavel: trata como vencida (apaga e devolve None),
nunca como sessao eterna.
"""
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import AuthSession, Base, User  # noqa: E402
from app.services import auth  # noqa: E402

UTC = timezone.utc


def _db(expires_at):
    e = create_engine("sqlite://")
    Base.metadata.create_all(e)
    db = sessionmaker(bind=e, autoflush=False)()
    user = User(email="a@b.com", password_hash="x")
    db.add(user)
    db.flush()
    db.add(AuthSession(user_id=user.id,
                       token_hash=auth._hash_token("tok"),
                       expires_at=datetime.utcnow() + timedelta(days=1)))
    db.commit()
    # como o Postgres timestamptz / legado NULL devolveria
    db.query(AuthSession).first().expires_at = expires_at
    return db


def test_expires_aware_futuro_aceita():
    db = _db((datetime.utcnow() + timedelta(days=1)).replace(tzinfo=UTC))
    user = auth.usuario_do_token(db, "tok")
    assert user is not None and user.email == "a@b.com", user


def test_expires_aware_passado_recusa_e_apaga():
    db = _db((datetime.utcnow() - timedelta(days=1)).replace(tzinfo=UTC))
    assert auth.usuario_do_token(db, "tok") is None
    assert db.query(AuthSession).count() == 0


def test_expires_null_recusa_e_apaga():
    db = _db(None)
    assert auth.usuario_do_token(db, "tok") is None
    assert db.query(AuthSession).count() == 0


if __name__ == "__main__":
    test_expires_aware_futuro_aceita()
    test_expires_aware_passado_recusa_e_apaga()
    test_expires_null_recusa_e_apaga()
    print("S-431 OK")
