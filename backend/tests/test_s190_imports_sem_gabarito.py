"""S-190 varredura 2026-12-24: imports without_answer honesto.

GET /imports contava without_answer so com correct_option IS NULL e
DELETE /imports/{id}/sem-gabarito apagava so essas. Questao legada
com gabarito invalido ("F", " ") ou gabarito em alternativa vazia
nao aparecia como sem gabarito na lista do arquivo (curadoria ja
mostra sem_gabarito pelo S-189) e o botao de apagar sem gabarito
nao a alcancava. Minusculo ("a") e valido e fica.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s190-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Question, SourceFile  # noqa: E402

client = TestClient(app)

_CASOS = [
    ("Valida?", {}),
    ("Minusculo?", {"correct_option": "a"}),
    ("Fora de A-E?", {"correct_option": "F"}),
    ("Espaco?", {"correct_option": " "}),
    ("Ausente?", {"correct_option": None}),
    ("Alternativa vazia?", {"correct_option": "E", "option_e": "   "}),
]


def _semear():
    db = SessionLocal()
    try:
        arq = SourceFile(owner_id="aluno:aparelho-s190",
                         original_name="prova-s190.txt", stored_path="x",
                         mime_type="text/plain", sha256="s190")
        db.add(arq)
        db.flush()
        for enunciado, kw in _CASOS:
            base = dict(owner_id="aluno:aparelho-s190",
                        source_file_id=arq.id,
                        subject="Direito Constitucional",
                        topic="Fundamentais", nivel="medio",
                        statement=enunciado,
                        option_a="certa", option_b="b", option_c="c",
                        option_d="d", option_e="e", correct_option="A",
                        answer_verified=False, needs_review=True,
                        review_reasons="teste s190")
            base.update(kw)
            db.add(Question(**base))
        db.commit()
        return arq.id
    finally:
        db.close()


def test_imports_without_answer_e_apagar_sem_gabarito_valido():
    arq_id = _semear()
    r = client.get("/imports?aluno=aparelho-s190")
    assert r.status_code == 200, (r.status_code, r.text)
    linha = [f for f in r.json() if f["id"] == arq_id]
    assert linha and linha[0]["without_answer"] == 4, r.json()

    r = client.delete(f"/imports/{arq_id}/sem-gabarito?aluno=aparelho-s190")
    assert r.status_code == 200, (r.status_code, r.text)
    assert r.json()["deleted_questions"] == 4, r.json()

    db = SessionLocal()
    try:
        restantes = sorted(q.statement for q in db.query(Question)
                           .filter_by(source_file_id=arq_id).all())
    finally:
        db.close()
    assert restantes == ["Minusculo?", "Valida?"], restantes
