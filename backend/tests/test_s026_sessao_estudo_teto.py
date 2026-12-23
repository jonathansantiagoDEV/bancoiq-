"""S-026: sessao de estudo nova sem teto.

POST /sessoes-estudo/iniciar e idempotente por client_id, mas cada
client_id novo grava uma SessaoEstudo nova (e deixa varias abertas ao
mesmo tempo), sem limite nenhum; visitante troca de id, entao teto por
dono nao segura. Correcao: teto de sessoes NOVAS por hora
(sessao_nova, logado pela conta, visitante pelo IP real); retomada
(mesmo client_id ou aberta sem client_id) nao queima cota. O
cronometro legitimo abre poucas sessoes por hora.
"""
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s026-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)


def _iniciar(headers, client_id):
    return client.post("/sessoes-estudo/iniciar?aluno=visitante-s026",
                       json={"client_id": client_id}, headers=headers)


def test_teto_de_sessoes_novas_por_hora():
    run = uuid.uuid4().hex[:8]
    headers = {"x-forwarded-for": "1.2.3.4, 9.9.9.26"}
    assert main._LIMITES_USO["sessao_nova"] == 120
    main._LIMITES_USO["sessao_nova"] = 2
    try:
        r1 = _iniciar(headers, f"s026-{run}-a")
        assert r1.status_code == 200, (r1.status_code, r1.text)
        assert r1.json()["retomada"] is False
        # retomada do mesmo client_id nao queima cota
        r = _iniciar(headers, f"s026-{run}-a")
        assert r.status_code == 200 and r.json()["retomada"] is True, r.text
        assert r.json()["id"] == r1.json()["id"]
        r2 = _iniciar(headers, f"s026-{run}-b")
        assert r2.status_code == 200 and r2.json()["retomada"] is False, r2.text
        # terceira sessao nova na hora: teto, sem gravar
        r3 = _iniciar(headers, f"s026-{run}-c")
        assert r3.status_code == 429, (r3.status_code, r3.text)
        # retomada continua valendo mesmo com o teto cheio
        r = _iniciar(headers, f"s026-{run}-b")
        assert r.status_code == 200 and r.json()["retomada"] is True, r.text
    finally:
        main._LIMITES_USO["sessao_nova"] = 120
