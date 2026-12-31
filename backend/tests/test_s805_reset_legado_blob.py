import hashlib, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import AuthSession, PasswordResetToken, User
from app.services import auth as auth_svc

TOKEN = "token-reset-teste-123"

def nova_db(token_hash_sql, expires_sql):
    eng = create_engine("sqlite://")
    Base.metadata.create_all(eng, tables=[User.__table__,
                                          AuthSession.__table__,
                                          PasswordResetToken.__table__])
    db = sessionmaker(bind=eng)()
    u = User(email="dono@exemplo.com", name="Teste",
             password_hash=auth_svc.hash_senha("senha-antiga-123"),
             email_verificado=False)
    db.add(u); db.commit(); db.refresh(u)
    h = hashlib.sha256(TOKEN.encode()).hexdigest()
    db.execute(text(
        "INSERT INTO password_reset_tokens "
        "(user_id, token_hash, expires_at, used_at, created_at) "
        f"VALUES (:u, {token_hash_sql}, {expires_sql}, NULL, "
        "CURRENT_TIMESTAMP)"), {"u": u.id, "h": h})
    db.commit(); db.expunge_all()
    return db

def test_token_hash_blob_com_validade_futura_redefine():
    # token_hash legado em BLOB (padrao S-744/S-795) nao casava com
    # o texto do hash na reivindicacao: o dono com o link certo
    # ficava trancado fora. Hash legivel gravado vale igual.
    db = nova_db("CAST(:h AS BLOB)", "'2999-01-01 00:00:00'")
    assert db.execute(text(
        "SELECT typeof(token_hash) FROM password_reset_tokens")
    ).scalar() == "blob"
    assert auth_svc.redefinir_senha(db, TOKEN, "senha-nova-456") is True
    u = db.query(User).first()
    assert auth_svc.conferir_senha("senha-nova-456", u.password_hash)
    assert u.email_verificado is True
    # Uso unico continua: o mesmo token nao redefine de novo.
    assert auth_svc.redefinir_senha(db, TOKEN, "outra-senha-789") is False

def test_validade_ilegivel_ou_vencida_em_blob_nao_redefine_nem_500():
    # expires_at legado ilegivel ("lixo") ou vencido em BLOB passava
    # no >= do SQL (texto/blob ordenam acima da data) e o load da
    # linha estourava no processor DateTime: 500 no reset, sem
    # validade provavel. Sem validade provavel = nao redefine.
    for expires_sql in ("'lixo'", "CAST('2020-01-01 00:00:00' AS BLOB)"):
        db = nova_db(":h", expires_sql)
        assert auth_svc.redefinir_senha(
            db, TOKEN, "senha-nova-456") is False, expires_sql
        u = db.query(User).first()
        assert auth_svc.conferir_senha("senha-antiga-123", u.password_hash)
