"""S-618: identidade/enum de tarefa de agente GRAVADO com
caixa/espaco (" Spider " claimed_by, " Correction "/" High "
type/priority, " Mengao " sender, linha antiga) nao casava as
comparacoes cruas: heartbeat/responder davam 409 eterno para o
dono legitimo do claim, retry idempotente da criacao virava 409
falso (type/priority divergentes) ou tarefa duplicada (sender
fora do filtro) e o _task_out devolvia o enum sujo. No pedido
Spider da Lei seca, status gravado " Done "/" Pending " nao
casava o mapa de estado do main e a entrega nunca aparecia
(estado cru, questions vazias). S-605 normalizou o status nos
agents — claimed_by/type/priority/sender e o estado do pedido
ficaram.

Identidade/enum gravado normaliza (strip/caixa) na leitura e
nas comparacoes, igual ao status (S-605); titulo/corpo e
idempotency_key seguem exatos, fora do enum segue sem casar.
"""
import os
import sqlite3
import sys
import tempfile
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s618-")
_DB = os.path.join(_tmp, "test.db")
os.environ["DATABASE_URL"] = "sqlite:///" + _DB
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
os.environ["AGENT_KEY_SPIDER"] = "chave-de-teste-spider-s618"
os.environ["AGENT_KEY_MENGAO"] = "chave-de-teste-mengao-s618"

from fastapi.testclient import TestClient  # noqa: E402
from app import main  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app, raise_server_exceptions=False)
SPIDER = {"x-agent-key": "chave-de-teste-spider-s618"}
MENGAO = {"x-agent-key": "chave-de-teste-mengao-s618"}


def _criar(idem=None):
    r = client.post("/agents/tasks", headers=MENGAO, json={
        "idempotency_key": idem or f"s618-{uuid.uuid4().hex[:8]}",
        "type": "correction", "priority": "high",
        "title": "Titulo", "body": "Corpo"})
    assert r.status_code == 201, r.text
    return r.json()


def _sujar(task_id, **campos):
    con = sqlite3.connect(_DB)
    for coluna, valor in campos.items():
        con.execute(f"UPDATE agent_tasks SET {coluna} = ? WHERE id = ?",
                    (valor, task_id))
    con.commit()
    con.close()


def test_claimed_by_caixa_heartbeat_e_responder():
    tarefa = _criar()
    lease = (datetime.utcnow() + timedelta(minutes=9)).isoformat()
    _sujar(tarefa["id"], status="claimed", claimed_by=" Spider ",
           lease_expires_at=lease)
    r = client.post(f"/agents/tasks/{tarefa['id']}/heartbeat",
                    headers=SPIDER)
    assert r.status_code == 200, r.text
    r = client.post(f"/agents/tasks/{tarefa['id']}/responses",
                    headers=SPIDER, json={"result": "done",
                                          "body": "feito"})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "done"
    assert r.json()["claimed_by"] == "spider", r.json()


def test_retry_idempotente_com_enum_e_sender_sujos():
    idem = f"s618-{uuid.uuid4().hex[:8]}"
    tarefa = _criar(idem)
    _sujar(tarefa["id"], sender=" Mengao ", type=" Correction ",
           priority=" High ")
    r = client.post("/agents/tasks", headers=MENGAO, json={
        "idempotency_key": idem, "type": "correction",
        "priority": "high", "title": "Titulo", "body": "Corpo"})
    assert r.status_code == 200, r.text
    assert r.json()["id"] == tarefa["id"], r.json()
    assert r.json()["sender"] == "mengao", r.json()
    assert r.json()["type"] == "correction", r.json()
    assert r.json()["priority"] == "high", r.json()


def test_pedido_spider_status_caixa_estado():
    for status, estado in ((" Pending ", "enviado"),
                           (" Claimed ", "gerando"),
                           (" Blocked ", "erro")):
        tarefa = SimpleNamespace(
            id=618, status=status,
            body='{"lei": "cf88", "titulo": "CF", "articles": "5",'
                 ' "quantidade": 5, "labels": [], "missing": []}')
        out = main._spider_pedido_out(None, tarefa)
        assert out["estado"] == estado, (status, out)
        assert out["aviso"] or out["erro"], (status, out)


if __name__ == "__main__":
    test_claimed_by_caixa_heartbeat_e_responder()
    test_retry_idempotente_com_enum_e_sender_sujos()
    test_pedido_spider_status_caixa_estado()
    print("S-618 OK")
