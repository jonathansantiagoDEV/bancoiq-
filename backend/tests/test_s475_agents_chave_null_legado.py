"""S-475: AgentKey legada com key_hash/salt NULL derrubava
TODA rota /agents com TypeError (500), inclusive para a chave
valida do outro agente.

hmac.compare_digest(None, texto) estoura, e a linha NULL entra
tanto na varredura do _garantir (rotacao da chave do ambiente)
quanto na do _auth (todas as chaves nao revogadas). Linha sem
hash/salt texto nao autentica ninguem: e pulada na comparacao
(e revogada na rotacao, como qualquer chave fora do ambiente).
Chave valida segue entrando; chave errada segue 401.
"""
import os
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s475-")
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(_tmp, "t.db")
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi import HTTPException  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import agents  # noqa: E402
from app.models import Base  # noqa: E402


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, autoflush=False,
                        expire_on_commit=False)()


def _request():
    return SimpleNamespace(headers={},
                           client=SimpleNamespace(host="127.0.0.1"))


def _chave_valida(db):
    k = agents.AgentKey(agent="spider", salt="sal",
                        key_hash=agents._hash("sal", "chave-certa"),
                        scopes=agents.ESCOPOS["spider"])
    db.add(k)
    db.commit()
    return k


def _chave_null(db):
    k = agents.AgentKey(agent="mengao", salt="sal",
                        key_hash="x", scopes=agents.ESCOPOS["mengao"])
    db.add(k)
    db.commit()
    # como uma linha legada NULL devolveria (coluna antiga sem
    # NOT NULL); set_committed_value simula a leitura sem sujar
    # a sessao, senao o commit do _garantir tenta gravar o NULL
    # no schema novo do SQLite de teste e estoura IntegrityError
    from sqlalchemy.orm.attributes import set_committed_value
    set_committed_value(k, "key_hash", None)
    set_committed_value(k, "salt", None)
    return k


def test_auth_com_linha_null_ao_lado_da_valida():
    db = _db()
    valida = _chave_valida(db)
    _chave_null(db)
    agents._garantir_original = agents._garantir
    agents._garantir = lambda _db: None
    try:
        k = agents._auth(_request(), db, "chave-certa")
        assert k.id == valida.id, k
        try:
            agents._auth(_request(), db, "chave-errada")
            raise AssertionError("chave errada tinha que dar 401")
        except HTTPException as exc:
            assert exc.status_code == 401, exc.status_code
    finally:
        agents._garantir = agents._garantir_original


def test_garantir_rotacao_com_linha_null():
    db = _db()
    null = _chave_null(db)
    os.environ["AGENT_KEY_MENGAO"] = "chave-nova-do-ambiente"
    try:
        agents._garantir(db)  # nao pode estourar no compare_digest
    finally:
        os.environ.pop("AGENT_KEY_MENGAO", None)
    # a NULL nao e a chave do ambiente: sai revogada na rotacao e
    # a do ambiente nasce ativa (comportamento S-251 preservado)
    assert null.revoked_at is not None, null.revoked_at
    ativas = (db.query(agents.AgentKey)
              .filter(agents.AgentKey.agent == "mengao",
                      agents.AgentKey.revoked_at.is_(None)).all())
    assert len(ativas) == 1, ativas
    assert ativas[0].key_hash == agents._hash(ativas[0].salt,
                                              "chave-nova-do-ambiente")


if __name__ == "__main__":
    test_auth_com_linha_null_ao_lado_da_valida()
    test_garantir_rotacao_com_linha_null()
    print("S-475 OK")
