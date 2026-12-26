"""S-266: idempotency_key truncada em 120 em silencio.

POST /agents/tasks cortava a chave em 120: duas chaves que so diferem
depois do 120o caractere colidiam e a segunda tarefa nao nascia
(recebia 200 com a primeira). Regra: chave >120 recusa 422 (mesmo
padrao do titulo >300); exatamente 120 cria, repeticao identica
devolve 200 com a mesma tarefa, e duas de 120 diferindo no ultimo
caractere sao duas tarefas.
"""
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s266-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
os.environ["AGENT_KEY_SPIDER"] = "chave-de-teste-spider-s266"
os.environ["AGENT_KEY_MENGAO"] = "chave-de-teste-mengao-s266"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

client = TestClient(app, raise_server_exceptions=False)
MENGAO = {"x-agent-key": "chave-de-teste-mengao-s266"}


def _criar(chave):
    return client.post("/agents/tasks", headers=MENGAO, json={
        "idempotency_key": chave, "title": "x", "body": "y"})


def test_chave_maior_que_120_recusa_422():
    u = uuid.uuid4().hex
    assert _criar((u + "a" * 121)[:121]).status_code == 422
    # o par que colidia no truncamento: nenhuma das duas nasce
    assert _criar((u + "b" * 120)[:120] + "1").status_code == 422
    assert _criar((u + "b" * 120)[:120] + "2").status_code == 422


def test_chave_120_cria_e_repete_200_mesma():
    chave = (uuid.uuid4().hex + "c" * 120)[:120]
    r1 = _criar(chave)
    assert r1.status_code == 201, r1.text
    r2 = _criar(chave)
    assert r2.status_code == 200, r2.text
    assert r2.json()["id"] == r1.json()["id"]


def test_duas_de_120_diferindo_no_ultimo_sao_duas():
    base = (uuid.uuid4().hex + "d" * 119)[:119]
    r1 = _criar(base + "1")
    r2 = _criar(base + "2")
    assert r1.status_code == 201, r1.text
    assert r2.status_code == 201, r2.text
    assert r1.json()["id"] != r2.json()["id"]


if __name__ == "__main__":
    test_chave_maior_que_120_recusa_422()
    test_chave_120_cria_e_repete_200_mesma()
    test_duas_de_120_diferindo_no_ultimo_sao_duas()
    print("S-266 OK")
