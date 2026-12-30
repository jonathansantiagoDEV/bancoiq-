"""S-642: needs_review/arquivada legados em texto ("true")
nao casavam o isnot(True) de /stats, /errors e /disciplinas:
tentativa de questao em curadoria/arquivada contava nas
estatisticas e na media, o erro dela voltava ao quadro e a
disciplina contava questao fora do acervo. S-604 leu
is_correct pelo CAST e S-631 as flags na fila/montar — as
contagens do main ficaram.

Flag afirmativa explicita (true/1/sim pelo CAST) exclui das
tres telas; negativa em texto segue contando, sem apagar
tentativa nem questao.
"""
import json
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s642-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import main  # noqa: E402
from app.models import Attempt, Base, Question  # noqa: E402

DONO = "user:642"
AGORA = datetime(2026, 12, 30, 12, 0)


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    ids = []
    for enunciado, segundos in (("Em curadoria?", 999),
                                ("Arquivada?", 999), ("Boa?", 10)):
        q = Question(owner_id=DONO, subject="Direito Constitucional",
                     topic="Art. 5", statement=enunciado,
                     option_a="A", option_b="B", option_c="C",
                     option_d="D", option_e="E", correct_option="A",
                     answer_verified=True, needs_review=False,
                     arquivada=False)
        db.add(q)
        db.flush()
        ids.append(q.id)
        db.add(Attempt(owner_id=DONO, question_id=q.id,
                       is_correct=False, selected_option="B",
                       elapsed_seconds=segundos, created_at=AGORA))
    db.commit()
    with engine.begin() as conn:
        conn.execute(text("UPDATE questions SET needs_review='true'"
                          " WHERE id=:i"), {"i": ids[0]})
        conn.execute(text("UPDATE questions SET arquivada='sim'"
                          " WHERE id=:i"), {"i": ids[1]})
        conn.execute(text("UPDATE questions SET needs_review='false',"
                          " arquivada='false' WHERE id=:i"),
                     {"i": ids[2]})
    db.expire_all()
    return db, ids


def test_stats_erros_disciplinas_fora_curadoria_texto():
    db, ids = _db()
    stats = main.stats(request=None, preset="", aluno=DONO, db=db)
    json.dumps(stats.model_dump(), allow_nan=False)
    assert stats.total_questions == 1, stats
    assert stats.attempts == 1 and stats.correct == 0, stats
    assert stats.avg_seconds == 10, stats
    erros = main.errors(request=None, preset="", aluno=DONO, db=db)
    assert [q.id for nb in erros.notebooks
            for q in nb.questions] == [ids[2]], erros
    disciplinas = main.disciplinas(request=None, aluno=DONO, db=db)
    por_nome = {d["disciplina"]: d["questoes"] for d in disciplinas}
    assert por_nome["Direito Constitucional"] == 1, disciplinas


if __name__ == "__main__":
    test_stats_erros_disciplinas_fora_curadoria_texto()
    print("S-642 OK")
