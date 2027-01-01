import os, sys, types
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
try:
    from app.services import banco  # noqa: F401
except ImportError:
    _banco = types.ModuleType("app.services.banco")
    _banco.owners_visiveis = lambda db, dono: [dono]
    _banco.chave_enunciado = lambda statement: ""
    _banco.acervo_visivel = lambda db, dono: True
    sys.modules["app.services.banco"] = _banco
    import app.services as _pkg
    _pkg.banco = _banco
try:
    from app.services import sessoes_estudo  # noqa: F401
except ImportError:
    _sess = types.ModuleType("app.services.sessoes_estudo")
    _sess.DURACAO_MAX_SEGUNDOS = 12 * 60 * 60
    _sess._segundos_legado = lambda v: v if isinstance(v, int) else 0
    sys.modules["app.services.sessoes_estudo"] = _sess
    import app.services as _pkg
    _pkg.sessoes_estudo = _sess
from types import SimpleNamespace
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.config import settings
settings.admin_emails = "admin@exemplo.com"
from app.database import Base
from app.models import AcessoComercial, User
from app import mcp_connector as mcp
mcp._tabelas_ok = True  # tabelas criadas abaixo, sem tocar no engine real

SEGREDO = "segredo-de-teste-1234567890"

def nova_db():
    eng = create_engine("sqlite://")
    Base.metadata.create_all(
        eng, tables=[User.__table__, AcessoComercial.__table__,
                     mcp.McpKey.__table__, mcp.McpAudit.__table__])
    db = sessionmaker(bind=eng)()
    u = User(email="admin@exemplo.com", name="Teste",
             password_hash="x", email_verificado=True)
    db.add(u); db.commit(); db.refresh(u); uid = u.id
    k = mcp.McpKey(user_id=uid, nome="Minha IA", prefixo="abcdef123456",
                   salt="sal", key_hash=mcp._hash("sal", SEGREDO))
    db.add(k); db.commit(); db.refresh(k)
    # Datas legadas ilegiveis/BLOB e revoked_at vazio (nao revogada,
    # padrao S-805): o load cru da McpKey estourava no processor
    # DateTime e o filtro revoked_at IS NULL excluía a chave ativa.
    db.execute(text(
        "UPDATE mcp_keys SET created_at='lixo', "
        "last_used_at=CAST('2026-01-02 03:04:05' AS BLOB), "
        "revoked_at=''"))
    db.commit(); db.expunge_all()
    return db, uid

def pedido():
    return SimpleNamespace(
        headers={"authorization": f"Bearer edt_abcdef123456.{SEGREDO}"},
        client=SimpleNamespace(host="127.0.0.1"))

def test_chave_mcp_legada_lista_e_autentica():
    db, uid = nova_db()
    u = db.query(User).filter_by(id=uid).first()
    lista = mcp.listar_chaves(pedido(), user=u, db=db)
    assert len(lista["chaves"]) == 1, lista
    chave = lista["chaves"][0]
    assert chave["revogada"] is False, chave
    assert chave["criada_em"] is None, chave
    assert chave["ultimo_uso_em"] == "2026-01-02T03:04:05Z", chave
    k, dono = mcp._auth_chave(pedido(), db)
    assert dono.id == uid
    # Controle: revogar pela rota funciona e a revogada fica fora.
    r = mcp.revogar_chave(k.id, pedido(), user=u, db=db)
    assert r["revogada"] is True, r
    db.expunge_all()
    try:
        mcp._auth_chave(pedido(), db)
        raise AssertionError("chave revogada autenticou")
    except Exception as exc:
        assert getattr(exc, "status_code", None) == 401, exc
