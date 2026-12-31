import hashlib, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.config import settings
settings.admin_emails = "admin@exemplo.com"
from app.database import Base
from app.models import AuthSession, User
from app.services import auth as auth_svc

def nova_db():
    eng = create_engine("sqlite://")
    Base.metadata.create_all(eng, tables=[User.__table__, AuthSession.__table__])
    db = sessionmaker(bind=eng)()
    u = User(email="comprador@exemplo.com", name="Teste",
             password_hash="x", email_verificado=True)
    db.add(u); db.commit(); db.refresh(u)
    return db, u

def sessao_legada(db, u, expires_sql, token="tok-teste"):
    db.execute(text(
        "INSERT INTO auth_sessions (user_id, token_hash, expires_at, created_at) "
        f"VALUES (:u, :h, {expires_sql}, CURRENT_TIMESTAMP)"),
        {"u": u.id, "h": hashlib.sha256(token.encode()).hexdigest()})
    db.commit(); db.expunge_all()
    return token

def test_expires_at_blob_futuro_libera_o_dono():
    db, u = nova_db(); uid = u.id
    token = sessao_legada(db, u, "CAST('2999-01-01 00:00:00' AS BLOB)")
    dono = auth_svc.usuario_do_token(db, token)
    assert dono is not None and dono.id == uid

def test_expires_at_ilegivel_e_vencida_nao_derrubam_com_erro():
    # Ilegivel no load do ORM estourava ValueError/TypeError e toda
    # rota autenticada (gate incluso) respondia 500, ate p/ admin.
    db, u = nova_db()
    token = sessao_legada(db, u, "'lixo'")
    assert auth_svc.usuario_do_token(db, token) is None
    assert db.query(AuthSession).count() == 0  # sessao morta apagada
    db2, u2 = nova_db()
    token2 = sessao_legada(db2, u2, "'2020-01-01 00:00:00'")
    assert auth_svc.usuario_do_token(db2, token2) is None
    # Token fora de tipo tambem e so sessao invalida, nunca erro.
    assert auth_svc.usuario_do_token(db2, b"tok") is None

def test_uma_sessao_ativa_continua_valendo():
    db, u = nova_db()
    token1, _ = auth_svc.criar_sessao(db, u)
    token2, _ = auth_svc.criar_sessao(db, u)
    assert auth_svc.usuario_do_token(db, token1) is None
    dono = auth_svc.usuario_do_token(db, token2)
    assert dono is not None and dono.id == u.id
