"""S-314: idempotency_key repetida com payload diferente devolvia a
tarefa antiga com 200 em silencio.

POST /agents/tasks achava a tarefa pela chave e retornava 200 sem
comparar o payload: quem reusava a chave com outro titulo/corpo
achava que criou a tarefa nova, mas ela nunca nasceu.

Correcao: comparar type/title/body/priority gravados com os
recebidos, na forma normalizada que a criacao aplica (strip/caixa
dos enums, S-283; defaults correction/normal; campo nao-texto vale
vazio, S-212). Divergiu -> 409 com mensagem clara; igual -> 200
idempotente como antes, inclusive retry com enum em caixa/espaco
diferente ou default explicito no lugar de omitido. Titulo/corpo nao
tem strip na criacao, entao espaco a mais neles e payload diferente.
"""
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s314-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
os.environ["AGENT_KEY_SPIDER"] = "chave-de-teste-spider-s314"
os.environ["AGENT_KEY_MENGAO"] = "chave-de-teste-mengao-s314"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

client = TestClient(app, raise_server_exceptions=False)
MENGAO = {"x-agent-key": "chave-de-teste-mengao-s314"}

_BASE = {"type": "correction", "title": "titulo original",
         "body": "corpo original", "priority": "high"}


def _chave():
    return f"s314-{uuid.uuid4().hex[:12]}"


def _criar(chave, **mudancas):
    payload = {"idempotency_key": chave, **_BASE, **mudancas}
    return client.post("/agents/tasks", headers=MENGAO, json=payload)


def test_payload_diferente_mesma_chave_409():
    for campo, valor in (("title", "titulo trocado"),
                         ("body", "corpo trocado"),
                         ("type", "bug"),
                         ("priority", "low")):
        chave = _chave()
        r1 = _criar(chave)
        assert r1.status_code == 201, r1.text
        r2 = _criar(chave, **{campo: valor})
        assert r2.status_code == 409, (campo, r2.status_code, r2.text)
        assert "idempotency" in r2.text.lower(), r2.text
        # a tarefa original segue intacta e o retry identico volta 200
        r3 = _criar(chave)
        assert r3.status_code == 200, r3.text
        assert r3.json()["id"] == r1.json()["id"]
        assert r3.json()[campo] == _BASE[campo]


def test_retry_identico_200_mesma_tarefa():
    chave = _chave()
    r1 = _criar(chave)
    assert r1.status_code == 201, r1.text
    r2 = _criar(chave)
    assert r2.status_code == 200, r2.text
    assert r2.json()["id"] == r1.json()["id"]


def test_retry_enum_caixa_e_espaco_200():
    # criado com caixa/espaco (normaliza na gravacao, S-283)
    chave = _chave()
    r1 = _criar(chave, type=" Correction ", priority=" HIGH ")
    assert r1.status_code == 201, r1.text
    assert r1.json()["type"] == "correction"
    assert r1.json()["priority"] == "high"
    # retry identico no conteudo, outra caixa: 200, nao 409 falso
    r2 = _criar(chave, type="CORRECTION", priority="High")
    assert r2.status_code == 200, r2.text
    assert r2.json()["id"] == r1.json()["id"]


def test_retry_default_explicito_200():
    # criado sem type/priority (defaults correction/normal)
    chave = _chave()
    r1 = client.post("/agents/tasks", headers=MENGAO, json={
        "idempotency_key": chave, "title": "t", "body": "b"})
    assert r1.status_code == 201, r1.text
    # retry explicitando os defaults, com caixa/espaco: mesmo payload
    r2 = client.post("/agents/tasks", headers=MENGAO, json={
        "idempotency_key": chave, "title": "t", "body": "b",
        "type": " Correction ", "priority": " NORMAL "})
    assert r2.status_code == 200, r2.text
    assert r2.json()["id"] == r1.json()["id"]


def test_titulo_com_espaco_a_mais_e_payload_diferente_409():
    # titulo/corpo nao sofrem strip na criacao: " x" != "x"
    chave = _chave()
    assert _criar(chave).status_code == 201
    r = _criar(chave, title=" titulo original")
    assert r.status_code == 409, r.text


if __name__ == "__main__":
    test_payload_diferente_mesma_chave_409()
    test_retry_identico_200_mesma_tarefa()
    test_retry_enum_caixa_e_espaco_200()
    test_retry_default_explicito_200()
    test_titulo_com_espaco_a_mais_e_payload_diferente_409()
    print("S-314 OK")
