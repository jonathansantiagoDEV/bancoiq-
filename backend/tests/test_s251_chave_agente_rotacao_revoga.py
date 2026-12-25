"""S-251 GRAVE: rotacionar AGENT_KEY_* nao revogava a chave antiga.

_garantir so ADICIONAVA o hash novo; _auth aceitava qualquer AgentKey
com revoked_at nulo. Chave vazada continuava valida apos rotacionar a
variavel no Render e ate apos remover a variavel (a docstring promete
401 sem as variaveis). Escopos antigos tambem ficavam congelados.

Regra: a chave do ambiente e a unica ativa do agente; as demais sao
revogadas, sem variavel nenhuma ativa, e os escopos acompanham o
codigo. Revogacao manual da propria chave do ambiente e respeitada.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

os.environ.setdefault("DATABASE_URL", "sqlite://")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app import agents  # noqa: E402
from app.database import Base  # noqa: E402


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine, tables=[agents.AgentKey.__table__])
    return sessionmaker(bind=engine)()


def _ativas(db, agent="spider"):
    return [k for k in db.query(agents.AgentKey)
            .filter_by(agent=agent).all() if k.revoked_at is None]


def _vale(db, chave):
    return any(agents.hmac.compare_digest(k.key_hash, agents._hash(k.salt, chave))
               for k in _ativas(db))


def test_rotacao_revoga_antiga_e_sem_env_revoga_todas():
    db = _db()
    agents._tabelas_ok = True  # tabelas ja criadas no banco de teste
    os.environ["AGENT_KEY_SPIDER"] = "chave-um-de-teste"
    os.environ.pop("AGENT_KEY_MENGAO", None)
    agents._garantir(db)
    assert _vale(db, "chave-um-de-teste")
    # escopo velho congelado e corrigido para o do codigo
    _ativas(db)[0].scopes = "tasks:read"
    db.commit()
    os.environ["AGENT_KEY_SPIDER"] = "chave-dois-de-teste"
    agents._garantir(db)
    assert _vale(db, "chave-dois-de-teste")
    assert not _vale(db, "chave-um-de-teste"), "chave antiga seguiu ativa"
    assert _ativas(db)[0].scopes == agents.ESCOPOS["spider"]
    os.environ.pop("AGENT_KEY_SPIDER", None)
    agents._garantir(db)
    assert not _vale(db, "chave-dois-de-teste"), "sem env seguiu ativa"
    assert _ativas(db) == []


if __name__ == "__main__":
    test_rotacao_revoga_antiga_e_sem_env_revoga_todas()
    print("s251 ok")
