"""S-039: ativar o acervo base sem teto de ativacoes novas.

POST /banco/ativar-base grava uma linha BancoUsuario por dono novo.
Para o mesmo dono e idempotente, mas visitante troca o id do aparelho
(?aluno=) a vontade: ids falsos em loop gravavam linhas para sempre,
sem limite nenhum. O uso legitimo e uma ativacao por conta/aparelho.
Correcao: teto de ativacoes NOVAS por hora (banco_base_novo em
_LIMITES_USO; logado pela conta, visitante pelo IP real); repetir com
a base ja ativada nao queima cota, nem com o teto cheio.
"""
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s039-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import BancoUsuario  # noqa: E402

client = TestClient(app)


def _linhas(prefixo):
    db = SessionLocal()
    try:
        return {b.owner_id for b in db.query(BancoUsuario).filter(
            BancoUsuario.owner_id.like(f"aluno:{prefixo}%")).all()}
    finally:
        db.close()


def test_teto_de_ativacoes_novas_visitante_por_ip():
    run = uuid.uuid4().hex[:8]
    a, b, c = f"s039{run}a", f"s039{run}b", f"s039{run}c"
    assert main._LIMITES_USO["banco_base_novo"] == 20
    main._LIMITES_USO["banco_base_novo"] = 2
    try:
        cab = {"x-forwarded-for": "1.2.3.4, 9.9.9.39"}
        for aluno in (a, b):
            r = client.post(f"/banco/ativar-base?aluno={aluno}",
                            headers=cab)
            assert r.status_code == 200, (r.status_code, r.text)
            assert r.json()["base_ativada"] is True
        # repetir com a base ja ativada nao queima cota (idempotente)
        r = client.post(f"/banco/ativar-base?aluno={a}", headers=cab)
        assert r.status_code == 200, (r.status_code, r.text)
        # terceiro dono novo do mesmo IP estoura o teto e nao grava linha
        r = client.post(f"/banco/ativar-base?aluno={c}", headers=cab)
        assert r.status_code == 429, (r.status_code, r.text)
        assert _linhas(f"s039{run}") == {f"aluno:{a}", f"aluno:{b}"}
        # outro IP tem cota propria
        r = client.post(f"/banco/ativar-base?aluno={c}",
                        headers={"x-forwarded-for": "1.2.3.4, 9.9.9.40"})
        assert r.status_code == 200, (r.status_code, r.text)
        assert r.json()["base_ativada"] is True
    finally:
        main._LIMITES_USO["banco_base_novo"] = 20
