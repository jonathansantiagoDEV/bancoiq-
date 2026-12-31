import hashlib, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import AuthSession, PasswordResetToken, User
from app.services import auth as auth_svc

TOKEN = "token-de-reset-teste-s817-0123456789"

def nova_db():
    eng = create_engine("sqlite://")
    Base.metadata.create_all(eng, tables=[User.__table__,
                                          AuthSession.__table__,
                                          PasswordResetToken.__table__])
    db = sessionmaker(bind=eng)()
    u = User(email="dono@exemplo.com", name="Teste",
             password_hash=auth_svc.hash_senha("senha-antiga-123"),
             email_verificado=True)
    db.add(u); db.commit(); db.refresh(u)
    # Datas legadas ilegiveis na linha do usuario (padrao S-744):
    # o load cru do User estourava no processor DateTime.
    db.execute(text("UPDATE users SET created_at='lixo', "
                    "termos_aceitos_em='lixo'"))
    db.commit(); db.expunge_all()
    return db

def test_sessao_valida_nao_500_com_datas_legadas_do_usuario():
    # usuario_do_token carregava o User inteiro: created_at/
    # termos_aceitos_em legados ilegiveis davam 500 em toda rota
    # autenticada, inclusive p/ o dono/admin com sessao valida.
    db = nova_db()
    u = db.query(User.id).first()
    token = "token-de-sessao-teste-s817-0123456789"
    db.execute(text(
        "INSERT INTO auth_sessions (user_id, token_hash, expires_at, "
        "created_at) VALUES (:u, :h, '2999-01-01 00:00:00', "
        "CURRENT_TIMESTAMP)"),
        {"u": u[0], "h": hashlib.sha256(token.encode()).hexdigest()})
    db.commit(); db.expunge_all()
    dono = auth_svc.usuario_do_token(db, token)
    assert dono is not None and dono.email == "dono@exemplo.com"

def test_reset_valido_nao_500_com_datas_legadas_do_usuario():
    # Mesma classe no redefinir_senha (S-805 saneou o token, nao
    # a linha do usuario): link certo + data legada = 500 e o
    # dono nao recuperava a conta.
    db = nova_db()
    uid = db.query(User.id).first()[0]
    db.execute(text(
        "INSERT INTO password_reset_tokens "
        "(user_id, token_hash, expires_at, used_at, created_at) "
        "VALUES (:u, :h, '2999-01-01 00:00:00', NULL, "
        "CURRENT_TIMESTAMP)"),
        {"u": uid, "h": hashlib.sha256(TOKEN.encode()).hexdigest()})
    db.commit(); db.expunge_all()
    assert auth_svc.redefinir_senha(db, TOKEN, "senha-nova-456") is True
    db.expunge_all()
    hash_novo = db.query(User.password_hash).first()[0]
    assert auth_svc.conferir_senha("senha-nova-456", hash_novo)
