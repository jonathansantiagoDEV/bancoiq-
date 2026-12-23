"""S-030: reivindicar aparelho sem teto de vinculos novos.

POST /auth/reivindicar grava uma linha LocalClaim por id de aparelho
novo e roda a varredura de migracao inteira, sem limite nenhum: uma
conta logada podia reivindicar ids falsos sem parar, gravando linhas
para sempre. O uso legitimo e uma vez por aparelho da pessoa (celular,
PC). Correcao: teto de vinculos NOVOS por hora pela conta
(reivindicar_novo em _LIMITES_USO); repetir o mesmo aparelho ja
vinculado a propria conta nao queima cota, e conflito com outra conta
(409) tambem nao.
"""
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s030-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import LocalClaim  # noqa: E402

client = TestClient(app)


def _conta(run, ip):
    r = client.post(
        "/auth/registrar",
        json={"email": f"s030-{run}@exemplo.com", "senha": "senha-de-teste-1",
              "nome": "Teste", "aceitou_termos": True},
        headers={"x-forwarded-for": f"1.2.3.4, {ip}"})
    assert r.status_code == 200, (r.status_code, r.text)
    return {"authorization": f"Bearer {r.json()['token']}"}


def _claims(prefixo):
    db = SessionLocal()
    try:
        return {c.local_id for c in db.query(LocalClaim).filter(
            LocalClaim.local_id.like(f"aluno:{prefixo}%")).all()}
    finally:
        db.close()


def test_teto_de_vinculos_novos_por_conta():
    run = uuid.uuid4().hex[:8]
    headers = _conta(run, "9.9.9.30")
    assert main._LIMITES_USO["reivindicar_novo"] == 20
    main._LIMITES_USO["reivindicar_novo"] = 2
    try:
        for aparelho in (f"{run}-a", f"{run}-b"):
            r = client.post("/auth/reivindicar", headers=headers,
                            json={"aluno": aparelho})
            assert r.status_code == 200, (r.status_code, r.text)
        # repetir aparelho ja vinculado a propria conta nao queima cota
        r = client.post("/auth/reivindicar", headers=headers,
                        json={"aluno": f"{run}-a"})
        assert r.status_code == 200, (r.status_code, r.text)
        # terceiro aparelho NOVO estoura o teto e nao grava vinculo
        r = client.post("/auth/reivindicar", headers=headers,
                        json={"aluno": f"{run}-c"})
        assert r.status_code == 429, (r.status_code, r.text)
        assert _claims(run) == {f"aluno:{run}-a", f"aluno:{run}-b"}
        # outra conta tem cota propria: conflito 409 no aparelho alheio
        # nao queima, e ela ainda vincula um aparelho novo dela
        outra = _conta(run + "x", "9.9.9.31")
        r = client.post("/auth/reivindicar", headers=outra,
                        json={"aluno": f"{run}-a"})
        assert r.status_code == 409, (r.status_code, r.text)
        r = client.post("/auth/reivindicar", headers=outra,
                        json={"aluno": f"{run}-c"})
        assert r.status_code == 200, (r.status_code, r.text)
    finally:
        main._LIMITES_USO["reivindicar_novo"] = 20
