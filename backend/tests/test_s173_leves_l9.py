"""S-173 lote leve L9 (auditoria 2026-12-23): contagens divergentes.

/stats excluia arquivadas nas tentativas mas nao na media de tempo
(nem tentativas sem correcao); /errors nao excluia arquivadas;
facetas por_fonte.sem_fonte ignorava fonte fora do trio conhecido e
assuntos truncava em 500 sem aviso. Correcao: mesma populacao nas
tres contagens, sem_fonte soma o resto, assuntos_total/truncados
avisam o corte (campos aditivos).
"""
import os
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s173-")
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(_tmp, "t.db")
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app import main  # noqa: E402
from app.database import Base  # noqa: E402
from app.models import Attempt, Question  # noqa: E402
from app.services import metadados  # noqa: E402

DONO = "aluno:testes173"
REQ = SimpleNamespace(headers={}, client=SimpleNamespace(host="127.0.0.1"))


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def _questao(db, **kw):
    q = Question(owner_id=DONO, subject="Direito Constitucional",
                 topic="Direitos fundamentais", statement="Enunciado?",
                 option_a="a", option_b="b", correct_option="A", **kw)
    db.add(q)
    db.flush()
    return q


def test_stats_media_e_errors_excluem_arquivada():
    db = _db()
    viva = _questao(db)
    arquivada = _questao(db, arquivada=True)
    db.add_all([
        Attempt(owner_id=DONO, question_id=viva.id, selected_option="B",
                is_correct=False, elapsed_seconds=10),
        Attempt(owner_id=DONO, question_id=arquivada.id, selected_option="B",
                is_correct=False, elapsed_seconds=1000),
        Attempt(owner_id=DONO, question_id=viva.id, selected_option="",
                is_correct=None, elapsed_seconds=1000),
    ])
    db.commit()
    s = main.stats(REQ, preset="", aluno=DONO, db=db)
    assert s.attempts == 1 and s.avg_seconds == 10, s
    e = main.errors(REQ, preset="", aluno=DONO, db=db)
    total = sum(t.attempts for t in e.topics)
    assert total == 1, e.topics
    assert [q.id for nb in e.notebooks for q in nb.questions] == [viva.id]


def test_facetas_sem_fonte_soma_desconhecida_e_avisa_corte():
    db = _db()
    _questao(db, fonte="oficial_fcc")
    _questao(db, fonte="fonte_legada_x")
    _questao(db, fonte="")
    db.commit()
    f = metadados.facetas(db, [DONO], {})
    assert f["por_fonte"] == {"oficial_fcc": 1, "inedita": 0,
                              "material_john": 0, "sem_fonte": 2}, f["por_fonte"]
    assert sum(f["por_fonte"].values()) == f["total"] == 3
    assert f["assuntos_total"] == len(f["assuntos"])
    assert f["assuntos_truncados"] == 0
