"""S-604: is_correct legado em texto ("false"/"true")/lixo (2) nas
telas do main era lido pelo ORM como True sempre (bool("false")):
erro antigo contava acerto em /stats (100%), sumia do quadro de
erros e do resumo de tentativas. S-595 corrigiu a revisao pelo
CAST p/ texto — stats/errors/resumo ficaram com a leitura crua.

Leitura pelo CAST + helper explicito: afirmativo/negativo vale,
resto vale sem acerto/erro provavel (fora das contagens e da
media), sem apagar tentativa.
"""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s604-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import main  # noqa: E402
from app.models import Attempt, Base, Question  # noqa: E402

AGORA = datetime(2026, 12, 30, 12, 0)
DONO = "user:604"


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    qids = []
    for enunciado in ("Questao erro texto?", "Questao acerto texto?",
                      "Questao lixo?"):
        q = Question(owner_id=DONO, subject="Direito Constitucional",
                     topic="Art. 5", statement=enunciado,
                     option_a="A", option_b="B", option_c="C",
                     option_d="D", option_e="E", correct_option="A",
                     answer_verified=True)
        db.add(q)
        db.commit()
        qids.append(q.id)
    for qid, ok, segundos in ((qids[0], False, 10), (qids[1], True, 20),
                              (qids[2], True, 999)):
        db.add(Attempt(owner_id=DONO, question_id=qid, is_correct=ok,
                       elapsed_seconds=segundos,
                       created_at=AGORA - timedelta(days=1)))
    db.commit()
    with engine.begin() as conn:
        conn.execute(text("UPDATE attempts SET is_correct = 'false'"
                          " WHERE question_id = :q"), {"q": qids[0]})
        conn.execute(text("UPDATE attempts SET is_correct = 'true'"
                          " WHERE question_id = :q"), {"q": qids[1]})
        conn.execute(text("UPDATE attempts SET is_correct = 2"
                          " WHERE question_id = :q"), {"q": qids[2]})
    db.expire_all()
    return db, qids


def test_erro_texto_conta_erro_nas_telas():
    db, qids = _db()
    stats = main.stats(request=None, preset="", aluno=DONO, db=db)
    json.dumps(stats.model_dump(), allow_nan=False)
    # so acerto/erro provaveis contam; o 2 (lixo) nao vira acerto
    assert stats.attempts == 2 and stats.correct == 1, stats
    assert stats.wrong == 1 and stats.avg_seconds == 15, stats
    erros = main.errors(request=None, preset="", aluno=DONO, db=db)
    ids = [q.id for nb in erros.notebooks for q in nb.questions]
    assert ids == [qids[0]], erros
    resumo = main.resumo_tentativas(request=None, aluno=DONO, db=db)
    assert resumo["answered_ids"] == sorted(qids[:2]), resumo
    assert resumo["error_ids"] == [qids[0]], resumo


if __name__ == "__main__":
    test_erro_texto_conta_erro_nas_telas()
    print("S-604 OK")
