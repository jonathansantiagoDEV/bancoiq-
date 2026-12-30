"""S-605: status de tarefa de agente GRAVADO com caixa/espaco
(" Pending "/" Claimed "/" Done ", linha antiga) nao casava
nenhuma comparacao crua: sumia da lista pending, claim dava 409
eterno, lease vencido nunca expirava e heartbeat/responder/
auditar recusavam a tarefa viva. S-283 normalizou o parametro
da consulta — o valor gravado ficou.

Status gravado normaliza (strip/caixa) na leitura e nos filtros
SQL, igual ao simulado (S-580); fora do enum segue sem casar.
"""
import os
import sqlite3
import sys
import tempfile
import uuid
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s605-")
_DB = os.path.join(_tmp, "test.db")
os.environ["DATABASE_URL"] = "sqlite:///" + _DB
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
os.environ["AGENT_KEY_SPIDER"] = "chave-de-teste-spider-s605"
os.environ["AGENT_KEY_MENGAO"] = "chave-de-teste-mengao-s605"

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app, raise_server_exceptions=False)
SPIDER = {"x-agent-key": "chave-de-teste-spider-s605"}
MENGAO = {"x-agent-key": "chave-de-teste-mengao-s605"}


def _criar():
    r = client.post("/agents/tasks", headers=MENGAO, json={
        "idempotency_key": f"s605-{uuid.uuid4().hex[:8]}",
        "type": "correction", "priority": "normal",
        "title": "x", "body": "y"})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _gravar(tid, **campos):
    conn = sqlite3.connect(_DB)
    try:
        for campo, valor in campos.items():
            conn.execute(
                f"UPDATE agent_tasks SET {campo} = ? WHERE id = ?",
                (valor, tid))
        conn.commit()
    finally:
        conn.close()


def test_pending_gravado_caixa_lista_e_claima():
    tid = _criar()
    _gravar(tid, status=" Pending ")
    r = client.get("/agents/tasks?status=pending", headers=SPIDER)
    assert r.status_code == 200, r.text
    achada = [t for t in r.json()["tasks"] if t["id"] == tid]
    assert achada and achada[0]["status"] == "pending", r.text
    r = client.post(f"/agents/tasks/{tid}/claim", headers=SPIDER)
    assert r.status_code == 200 and r.json()["status"] == "claimed", r.text
    # claimed gravado com caixa: heartbeat e responder reconhecem
    _gravar(tid, status=" Claimed ")
    r = client.post(f"/agents/tasks/{tid}/heartbeat", headers=SPIDER)
    assert r.status_code == 200, r.text
    r = client.post(f"/agents/tasks/{tid}/responses", headers=SPIDER,
                    json={"result": "done", "body": "feito"})
    assert r.status_code == 200 and r.json()["status"] == "done", r.text
    # done gravado com caixa: auditoria reconhece
    _gravar(tid, status=" Done ")
    r = client.post(f"/agents/tasks/{tid}/audit", headers=MENGAO,
                    json={"verdict": "approved", "body": "ok"})
    assert r.status_code == 200, r.text


def test_claimed_caixa_com_lease_vencido_expira():
    tid = _criar()
    r = client.post(f"/agents/tasks/{tid}/claim", headers=SPIDER)
    assert r.status_code == 200, r.text
    vencido = (datetime.utcnow() - timedelta(minutes=30)
               ).strftime("%Y-%m-%d %H:%M:%S.%f")
    _gravar(tid, status="CLAIMED", lease_expires_at=vencido)
    r = client.get("/agents/tasks?status=pending", headers=SPIDER)
    assert r.status_code == 200, r.text
    assert any(t["id"] == tid for t in r.json()["tasks"]), r.text


if __name__ == "__main__":
    test_pending_gravado_caixa_lista_e_claima()
    test_claimed_caixa_com_lease_vencido_expira()
    print("S-605 OK")
