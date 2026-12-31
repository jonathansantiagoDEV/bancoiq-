import hashlib, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import AuthSession, User
from app.services import auth as auth_svc

def nova_db():
    eng = create_engine("sqlite://")
    Base.metadata.create_all(eng, tables=[User.__table__,
                                          AuthSession.__table__])
    db = sessionmaker(bind=eng)()
    u = User(email="aluno@exemplo.com", name="Aluno", password_hash="x")
    db.add(u); db.commit(); db.refresh(u)
    return db, u

def test_sessao_com_token_hash_blob_continua_valida_e_revogavel():
    # S-757 pos CAST no expires_at legado, mas token_hash em BLOB
    # (mesma coluna antiga sem tipo forte dos S-744/S-769) nao
    # casava com o texto do hash na busca: sessao valida no
    # aparelho recebia 401 em toda rota, e o logout nao revogava
    # a linha. Hash legivel gravado vale, igual ao texto.
    db, u = nova_db(); uid = u.id
    token = "token-de-teste-descartavel"
    h = hashlib.sha256(token.encode()).hexdigest()
    db.execute(text(
        "INSERT INTO auth_sessions (user_id, token_hash, expires_at, "
        "created_at) VALUES (:u, CAST(:h AS BLOB), "
        "'2999-01-01 00:00:00', CURRENT_TIMESTAMP)"), {"u": uid, "h": h})
    db.commit(); db.expunge_all()
    assert db.execute(text(
        "SELECT typeof(token_hash) FROM auth_sessions")
    ).scalar() == "blob"
    dono = auth_svc.usuario_do_token(db, token)
    assert dono is not None and dono.id == uid
    # Token errado continua fora (nada afrouxado).
    assert auth_svc.usuario_do_token(db, "token-errado") is None
    auth_svc.revogar_token(db, token)
    assert auth_svc.usuario_do_token(db, token) is None
