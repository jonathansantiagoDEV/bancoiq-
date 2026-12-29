"""S-420: client_id de destaque >80 era truncado em silencio
(mesma classe do S-266/S-303/S-413): dois destaques cujos ids so
diferem depois do 80o caractere colidiam na mesma linha (o segundo
sumia no lote / sobrescrevia o primeiro) e removidos com id longo
apagava a linha do prefixo truncado."""
import os
import sys
import tempfile
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="editalize-s420-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/s420.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["BANCOIQ_KEEPALIVE"] = "0"
os.environ["UPLOAD_DIR"] = f"{_tmp}/up"
os.environ.pop("ADMIN_EMAILS", None)

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

c = TestClient(app, raise_server_exceptions=False)
ALUNO = "s420visitante"
PREFIXO = "d" * 80
ID_A = PREFIXO + "-aaaa"
ID_B = PREFIXO + "-bbbb"
AGORA = datetime.utcnow().isoformat() + "Z"


def _item(client_id, texto):
    return {"client_id": client_id, "scope": "lei:cf88:1",
            "inicio": 0, "fim": 5, "texto": texto,
            "atualizado_em": AGORA}


def test_ids_longos_distintos_nao_colidem():
    r = c.put(f"/destaques/sincronizar?aluno={ALUNO}", json={
        "itens": [_item(ID_A, "primeiro"), _item(ID_B, "segundo")],
        "removidos": []})
    assert r.status_code == 200 and r.json()["salvos"] == 2, r.text
    r = c.get(f"/destaques?aluno={ALUNO}")
    textos = sorted(i["texto"] for i in r.json()["itens"])
    assert textos == ["primeiro", "segundo"], r.text
    # reenvio identico continua idempotente (nao duplica)
    r = c.put(f"/destaques/sincronizar?aluno={ALUNO}", json={
        "itens": [_item(ID_A, "primeiro"), _item(ID_B, "segundo")],
        "removidos": []})
    assert r.status_code == 200, r.text
    r = c.get(f"/destaques?aluno={ALUNO}")
    assert len(r.json()["itens"]) == 2, r.text


def test_removido_longo_apaga_so_o_dele():
    r = c.put(f"/destaques/sincronizar?aluno={ALUNO}", json={
        "itens": [], "removidos": [ID_A]})
    assert r.status_code == 200 and r.json()["removidos"] == 1, r.text
    r = c.get(f"/destaques?aluno={ALUNO}")
    textos = [i["texto"] for i in r.json()["itens"]]
    assert textos == ["segundo"], r.text


if __name__ == "__main__":
    test_ids_longos_distintos_nao_colidem()
    test_removido_longo_apaga_so_o_dele()
    print("S-420 OK")
