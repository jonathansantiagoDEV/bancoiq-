"""S-029: cronograma da conta sem teto total de datas.

PUT /cronograma faz uniao das datas concluidas/puladas e nunca apaga,
mas nao tinha teto nenhum: a lista de entrada e ilimitada e a regex
aceitava data inexistente (9999-99-99, 2026-02-30). Um unico PUT com
milhoes de datas gravava uma linha gigante e o GET devolvia tudo a
cada sincronia. O uso legitimo e dia de estudo concluido/pulado (o
preset DPE-PB tem 76 dias). Correcao: teto total generoso por conta
(_CRONOGRAMA_MAX_DATAS, 10 anos de dias) e so data real de calendario
entra; data nova alem do teto fica de fora sem derrubar a sincronia
(o front guarda o local e reenvia), e o que ja estava gravado nunca
e apagado, mesmo acima do teto.
"""
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s029-")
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
        json={"email": f"s029-{run}@exemplo.com", "senha": "senha-de-teste-1",
              "nome": "Teste", "aceitou_termos": True},
        headers={"x-forwarded-for": "1.2.3.4, 9.9.9.29"})
    assert r.status_code == 200, (r.status_code, r.text)
    return {"authorization": f"Bearer {r.json()['token']}"}


def test_teto_total_de_datas_do_cronograma():
    run = uuid.uuid4().hex[:8]
    headers = _conta(run)
    assert main._CRONOGRAMA_MAX_DATAS == 3660
    main._CRONOGRAMA_MAX_DATAS = 3
    try:
        # data inexistente nao entra; data real entra
        r = client.put("/cronograma", headers=headers, json={"datas": [
            "2026-12-01", "9999-99-99", "2026-02-30", "2026-12-02"]})
        assert r.status_code == 200, (r.status_code, r.text)
        assert r.json()["datas"] == ["2026-12-01", "2026-12-02"], r.text
        # uniao continua valendo ate o teto
        r = client.put("/cronograma", headers=headers,
                       json={"datas": ["2026-12-03"]})
        assert r.json()["datas"] == ["2026-12-01", "2026-12-02",
                                     "2026-12-03"], r.text
        # data nova alem do teto fica de fora, sem erro e sem gravar;
        # reenviar as que ja existem continua valendo
        r = client.put("/cronograma", headers=headers, json={"datas": [
            "2026-12-01", "2026-12-04", "2026-12-05"]})
        assert r.status_code == 200, (r.status_code, r.text)
        assert r.json()["datas"] == ["2026-12-01", "2026-12-02",
                                     "2026-12-03"], r.text
        r = client.get("/cronograma", headers=headers)
        assert r.json()["datas"] == ["2026-12-01", "2026-12-02",
                                     "2026-12-03"], r.text
    finally:
        main._CRONOGRAMA_MAX_DATAS = 3660


def test_conta_acima_do_teto_nao_perde_o_que_tem():
    run = uuid.uuid4().hex[:8]
    headers = _conta(run)
    main._CRONOGRAMA_MAX_DATAS = 10
    try:
        datas = [f"2026-01-{dia:02d}" for dia in range(1, 6)]
        r = client.put("/cronograma", headers=headers,
                       json={"datas": datas})
        assert r.json()["datas"] == datas, r.text
        # teto baixado depois (conta antiga acima do teto): nada some,
        # so nao entra data nova
        main._CRONOGRAMA_MAX_DATAS = 3
        r = client.put("/cronograma", headers=headers,
                       json={"datas": ["2026-02-01"]})
        assert r.status_code == 200, (r.status_code, r.text)
        assert r.json()["datas"] == datas, r.text
    finally:
        main._CRONOGRAMA_MAX_DATAS = 3660
