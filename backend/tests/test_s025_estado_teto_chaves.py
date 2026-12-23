"""S-025: sincronia de estado da conta sem teto total de chaves.

PUT /estado limitava o lote (80 itens) e cada item (400 KB), mas o
padrao de chave e aberto (bancoiq_[a-z0-9_]{1,80}): repetir o PUT com
chaves novas gravava linhas sem limite, ate 400 KB cada, enchendo o
banco. As chaves legitimas do app sao ~35 prefixos (alguns com sufixo
do dono). Correcao: teto total de chaves por conta generoso
(_ESTADO_MAX_CHAVES); chave nova alem do teto volta em "recusadas" sem
derrubar o lote, e atualizar chave existente continua sempre valendo
(conta antiga acima do teto nao trava a sincronia).
"""
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s025-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)


def _conta(run):
    r = client.post(
        "/auth/registrar",
        json={"email": f"s025-{run}@exemplo.com", "senha": "senha-de-teste-1",
              "nome": "Teste", "aceitou_termos": True},
        headers={"x-forwarded-for": "1.2.3.4, 9.9.9.25"})
    assert r.status_code == 200, (r.status_code, r.text)
    return {"authorization": f"Bearer {r.json()['token']}"}


def _put(headers, itens):
    return client.put("/estado", json={"itens": itens}, headers=headers)


def _item(valor, quando=1000):
    return {"valor": valor, "atualizadoEm": quando}


def test_teto_total_de_chaves_do_estado():
    run = uuid.uuid4().hex[:8]
    headers = _conta(run)
    assert main._ESTADO_MAX_CHAVES == 200
    main._ESTADO_MAX_CHAVES = 3
    try:
        r = _put(headers, {f"bancoiq_teste_{i}": _item(i) for i in range(3)})
        assert r.status_code == 200, (r.status_code, r.text)
        assert len(r.json()["itens"]) == 3, r.text
        # chave nova alem do teto: recusada nomeada, lote nao cai,
        # atualizacao de existente no mesmo lote entra
        r = _put(headers, {"bancoiq_teste_nova": _item(99),
                           "bancoiq_teste_0": _item(100, quando=2000)})
        assert r.status_code == 200, (r.status_code, r.text)
        corpo = r.json()
        assert corpo["recusadas"] == ["bancoiq_teste_nova"], corpo
        assert "bancoiq_teste_nova" not in corpo["itens"], corpo
        assert corpo["itens"]["bancoiq_teste_0"]["valor"] == 100, corpo
        # repetir com outra chave nova continua recusando, sem gravar
        r = _put(headers, {"bancoiq_teste_outra": _item(1)})
        assert r.json()["recusadas"] == ["bancoiq_teste_outra"], r.text
        assert len(r.json()["itens"]) == 3, r.text
        # GET nao muda de forma
        r = client.get("/estado", headers=headers)
        assert r.status_code == 200 and len(r.json()["itens"]) == 3, r.text
    finally:
        main._ESTADO_MAX_CHAVES = 200
