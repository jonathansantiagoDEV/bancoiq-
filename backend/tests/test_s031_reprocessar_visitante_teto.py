"""S-031: reprocessar importacao de visitante sem teto.

POST /imports/{id}/parse roda extracao + montagem de questoes do
arquivo inteiro (ate 40 MB) a cada chamada. Logado ja paga a cota
importar_ia (S-018), mas visitante nao pagava nada: importar um
arquivo uma vez e reprocessar em loop prendia CPU do servidor sem
limite (id de visitante e trocavel, entao o teto e por IP real).
Correcao: recurso reprocessar_visitante em _LIMITES_USO, cobrado
pelo IP real antes de extrair; arquivo inexistente/alheio (404)
nao queima cota.
"""
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s031-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import SourceFile  # noqa: E402

client = TestClient(app)
_chamadas = {"extrair": 0}


def _extrair_falso(f, permitir_ia):
    _chamadas["extrair"] += 1


def _montar_falso(db, f, permitir_ia):
    return {"found": 0, "read": 0, "new": 0, "duplicates": 0,
            "pending_answer": 0, "problems": 0, "method": "teste"}


main._extract = _extrair_falso
main.build_questions = _montar_falso


def test_teto_de_reprocessar_visitante_por_ip():
    run = uuid.uuid4().hex[:8]
    aluno = f"s031{run}"
    db = SessionLocal()
    try:
        f = SourceFile(owner_id=f"aluno:{aluno}", original_name="prova.txt",
                       stored_path=os.path.join(_tmp, "prova.txt"),
                       mime_type="text/plain", sha256="0" * 64,
                       extracted_text="texto")
        db.add(f)
        db.commit()
        file_id = f.id
    finally:
        db.close()
    assert main._LIMITES_USO["reprocessar_visitante"] == 30
    main._LIMITES_USO["reprocessar_visitante"] = 2
    try:
        cab = {"x-forwarded-for": "1.2.3.4, 9.9.9.31"}
        # arquivo alheio/inexistente nao queima cota
        r = client.post(f"/imports/999999/parse?aluno={aluno}", headers=cab)
        assert r.status_code == 404, (r.status_code, r.text)
        for _ in range(2):
            r = client.post(f"/imports/{file_id}/parse?aluno={aluno}",
                            headers=cab)
            assert r.status_code == 200, (r.status_code, r.text)
        assert _chamadas["extrair"] == 2
        # terceiro reprocesso estoura o teto e nem extrai
        r = client.post(f"/imports/{file_id}/parse?aluno={aluno}",
                        headers=cab)
        assert r.status_code == 429, (r.status_code, r.text)
        assert _chamadas["extrair"] == 2
        # outro IP tem cota propria (id de visitante trocado nao zera)
        r = client.post(f"/imports/{file_id}/parse?aluno={aluno}",
                        headers={"x-forwarded-for": "1.2.3.4, 9.9.9.32"})
        assert r.status_code == 200, (r.status_code, r.text)
    finally:
        main._LIMITES_USO["reprocessar_visitante"] = 30
