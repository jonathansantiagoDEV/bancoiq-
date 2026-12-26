import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import Question
from app.services import offline

def test_retry_duplicada_devolve_gabarito():
    e = create_engine("sqlite://"); Base.metadata.create_all(e)
    db = sessionmaker(bind=e)()
    q = Question(owner_id="aluno:t", subject="Direito Constitucional", topic="X",
                 nivel="medio", statement="Questao?", option_a="a", option_b="b",
                 option_c="c", option_d="d", option_e="e", correct_option="B",
                 answer_verified=True)
    db.add(q); db.commit()
    item = {"question_id": q.id, "selected_option": "A", "client_id": "s299-retry-001"}
    r1 = offline.registrar_resposta(db, "aluno:t", dict(item)); db.commit()
    assert r1["status"] == "sincronizada" and r1["correct_option"] == "B", r1
    r2 = offline.registrar_resposta(db, "aluno:t", dict(item))
    assert r2["status"] == "duplicada", r2
    assert r2.get("answer_verified") is True and r2.get("correct_option") == "B", r2
    assert r2["is_correct"] is False
