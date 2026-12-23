"""S-023: sincronizar destaques sem teto enchia o banco.

O lote tinha teto (2000 itens), mas dava para repetir o PUT sem parar:
visitante (id trocavel) gravava destaques novos sem limite nenhum, cada
um com ate ~86 KB (texto+nota+dados), e o GET so devolve 5000 — alem
disso e lixo invisivel no banco. Correcao: teto de destaques NOVOS por
hora (logado pela conta, visitante pelo IP real, padrao S-021/S-022) e
teto total por dono alinhado ao GET. Atualizar/remover nao queima cota.
Sem 429: recusado volta no retorno (429 faria o front reagendar o sync
a cada 700 ms). Duplicado no mesmo lote nao duplica linha.
"""
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s023-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)


def _item(cid, texto="trecho"):
    return {"client_id": cid, "scope": "lei:cf", "inicio": 0, "fim": 6,
            "texto": texto, "atualizado_em": "2026-12-23T01:00:00Z"}


def _sync(aluno, itens, ip):
    return client.put(f"/destaques/sincronizar?aluno={aluno}",
                      json={"itens": itens, "removidos": []},
                      headers={"x-forwarded-for": f"1.2.3.4, {ip}"})


def test_teto_destaques_novos_por_ip_real():
    run = uuid.uuid4().hex[:8]
    main._uso_recente.clear()
    assert main._LIMITES_USO["destaque_novo"] == 2000
    main._LIMITES_USO["destaque_novo"] = 3
    try:
        r = _sync(f"visitante-{run}", [_item(f"a{run}-{i}") for i in range(5)], "9.9.9.3")
        assert r.status_code == 200, (r.status_code, r.text)
        assert r.json()["salvos"] == 3 and r.json()["recusados"] == 2, r.text
        # trocar o id de visitante nao zera o balde: chave e o IP real
        r = _sync(f"visitante-{run}-outro", [_item(f"b{run}")], "9.9.9.3")
        assert r.json()["salvos"] == 0 and r.json()["recusados"] == 1, r.text
        # outro IP sincroniza normal
        r = _sync(f"visitante-{run}-outro", [_item(f"b{run}")], "8.8.8.3")
        assert r.json()["salvos"] == 1, r.text
        # atualizar existente nao queima cota (mesmo IP estourado)
        r = _sync(f"visitante-{run}", [_item(f"a{run}-0", "editado")], "9.9.9.3")
        assert r.json()["salvos"] == 1 and r.json()["recusados"] == 0, r.text
    finally:
        main._LIMITES_USO["destaque_novo"] = 2000
        main._uso_recente.clear()


def test_teto_total_por_dono_e_duplicado_no_lote():
    run = uuid.uuid4().hex[:8]
    main._uso_recente.clear()
    assert main._MAX_DESTAQUES_DONO == 5000
    main._MAX_DESTAQUES_DONO = 2
    try:
        aluno = f"visitante-{run}"
        # duplicado no mesmo lote: uma linha so
        r = _sync(aluno, [_item(f"c{run}"), _item(f"c{run}", "segundo")], "9.9.9.4")
        assert r.json()["salvos"] == 1, r.text
        r = _sync(aluno, [_item(f"d{run}"), _item(f"e{run}")], "9.9.9.4")
        assert r.json()["salvos"] == 1 and r.json()["recusados"] == 1, r.text
        r = client.get(f"/destaques?aluno={aluno}")
        assert len(r.json()["itens"]) == 2, r.text
    finally:
        main._MAX_DESTAQUES_DONO = 5000
        main._uso_recente.clear()
