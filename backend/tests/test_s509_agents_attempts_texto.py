"""S-509: AgentTask legada com attempts gravado como texto
(coluna antiga sem tipo forte) derrubava toda rota /agents com
TypeError: _expirar comparava "lixo" >= 3 ao vencer o lease, e
claim/responder/audit repetiam a comparacao crua. _task_out ainda
devolvia attempts como texto para o cliente.

Texto numerico legitimo vale como numero ("2" = 2 tentativas);
lixo degrada para 0 sem apagar a tarefa, e claim de pending com
attempts texto volta a funcionar (1a tentativa).
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s509-")
os.environ["DATABASE_URL"] = "sqlite:///" + _tmp + "/x.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
os.environ.pop("AGENT_KEY_SPIDER", None)
os.environ.pop("AGENT_KEY_MENGAO", None)

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import agents  # noqa: E402
from app.models import Base  # noqa: E402


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    vencido = datetime.utcnow() - timedelta(minutes=1)
    for idem, attempts, status in (("s509-lixo", "lixo", "claimed"),
                                   ("s509-dois", "2", "claimed"),
                                   ("s509-pending", "lixo", "pending")):
        t = agents.AgentTask(sender="mengao", idempotency_key=idem,
                             type="correction", title="x", body="y",
                             status=status, claimed_by="spider",
                             attempts=0, lease_expires_at=vencido)
        db.add(t)
        db.commit()
        # como linha legada TEXT devolveria
        with engine.begin() as conn:
            conn.execute(text(
                "UPDATE agent_tasks SET attempts = :a WHERE id = :i"),
                {"a": attempts, "i": t.id})
        db.expire_all()
    db.add(agents.AgentKey(
        agent="spider", salt="sal",
        key_hash=agents._hash("sal", "chave-s509"),
        scopes=agents.ESCOPOS["spider"]))
    db.commit()
    return db


def test_attempts_texto_nao_derruba_expirar_nem_claim():
    db = _db()
    agents._expirar(db)  # nao pode estourar no "lixo" >= 3
    tarefas = {t.idempotency_key: t
               for t in db.query(agents.AgentTask).all()}
    # lease vencido: lixo vale 0 (volta pending), "2" vale 2
    assert tarefas["s509-lixo"].status == "pending", tarefas
    assert tarefas["s509-dois"].status == "pending", tarefas
    assert agents._task_out(tarefas["s509-lixo"])["attempts"] == 0
    assert agents._task_out(tarefas["s509-dois"])["attempts"] == 2
    # claim do pending com attempts texto: 1a tentativa, sem 409 eterno
    original = agents._garantir
    agents._garantir = lambda _db: None
    try:
        out = agents.claim(
            tarefas["s509-pending"].id,
            SimpleNamespace(headers={},
                            client=SimpleNamespace(host="127.0.0.1")),
            db, x_agent_key="chave-s509")
    finally:
        agents._garantir = original
    assert out["status"] == "claimed" and out["attempts"] == 1, out


if __name__ == "__main__":
    test_attempts_texto_nao_derruba_expirar_nem_claim()
    print("S-509 OK")
