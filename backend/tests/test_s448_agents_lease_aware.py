"""S-448: lease_expires_at aware (Postgres timestamptz, classe
S-387/S-428/S-431) comparado com utcnow() naive no responder de
agents.py derrubava a entrega com TypeError (500): a tarefa
claimed com lease valido nunca podia ser respondida.

Aware normaliza para UTC ingenuo antes de comparar (conversao de
verdade, nao so apagar o fuso: lease futuro em -03:00 segue
valido). Lease aware vencido segue 409.
"""
import asyncio
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s448-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
# chave pre-registrada no banco do teste (como em producao); sem
# variavel de ambiente o _garantir nao commita no meio do responder
# (o commit recarregaria o lease aware como naive no SQLite)
os.environ.pop("AGENT_KEY_SPIDER", None)
os.environ.pop("AGENT_KEY_MENGAO", None)

from fastapi import HTTPException  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import agents  # noqa: E402
from app.models import Base  # noqa: E402


class _Req:
    headers = {}
    client = SimpleNamespace(host="127.0.0.1")

    async def body(self):
        return json.dumps({"result": "done", "body": "entrega"}).encode()

    async def json(self):
        return {"result": "done", "body": "entrega"}


def _db_com_tarefa(lease_aware):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)()
    t = agents.AgentTask(
        sender="mengao", idempotency_key="s448", type="correction",
        title="x", body="y", status="claimed", claimed_by="spider",
        attempts=1,
        lease_expires_at=datetime.utcnow() + timedelta(minutes=10))
    db.add(t)
    db.add(agents.AgentKey(
        agent="spider", salt="sal-teste",
        key_hash=agents._hash("sal-teste", "chave-de-teste-spider-s448"),
        scopes=agents.ESCOPOS["spider"]))
    db.commit()
    # como o Postgres timestamptz devolveria
    t.lease_expires_at = lease_aware
    return db, t.id


def _responder(db, tid):
    # No Postgres o _expirar compara timestamptz no SQL e mantem o
    # lease futuro; no SQLite a hora de parede (-03:00) pareceria
    # vencida. E o commit do _garantir recarregaria o lease aware
    # como naive no SQLite. Neutraliza os dois (tabelas/chave ja
    # garantidas, como em producao; _auth segue real) p/ testar a
    # comparacao do responder, que e onde o TypeError mora.
    originais = agents._expirar, agents._garantir
    agents._expirar = lambda db_: None
    agents._garantir = lambda db_: None
    try:
        return asyncio.run(agents.responder(
            tid, _Req(), db, x_agent_key="chave-de-teste-spider-s448"))
    finally:
        agents._expirar, agents._garantir = originais


def test_lease_aware_futuro_em_menos_tres_responde():
    fuso = timezone(timedelta(hours=-3))
    lease = (datetime.now(timezone.utc) + timedelta(minutes=10)).astimezone(fuso)
    db, tid = _db_com_tarefa(lease)
    out = _responder(db, tid)
    assert out["status"] == "done", out


def test_lease_aware_vencido_segue_409():
    lease = datetime.now(timezone.utc) - timedelta(minutes=1)
    db, tid = _db_com_tarefa(lease)
    try:
        _responder(db, tid)
    except HTTPException as exc:
        assert exc.status_code == 409, exc.status_code
    else:
        raise AssertionError("lease vencido nao pode responder")


if __name__ == "__main__":
    test_lease_aware_futuro_em_menos_tres_responde()
    test_lease_aware_vencido_segue_409()
    print("S-448 OK")
