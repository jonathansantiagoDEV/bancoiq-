"""S-703: flags legadas em texto nos indicadores do Hoje
(cockpit.hoje): needs_review/arquivada="true"/" sim " nao
casavam o isnot(True) cru e tentativa de questao em Curadoria/
arquivada entrava nos indicadores; is_correct="false" contava
acerto (bool cru) e is_correct lixo entrava no total.
S-253 excluiu curadoria/arquivada e S-692 saneou o agregado de
topicos; os indicadores do Hoje ficaram crus.

Leitura pelo CAST p/ texto: curadoria/arquivada afirmativa sai,
so afirmativo/negativo explicito pontua; lixo fora do total."""
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s703-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Attempt, Base, Question  # noqa: E402
from app.services import cockpit  # noqa: E402

AGORA = datetime(2026, 12, 30, 15, 0)  # 12h em America/Fortaleza
DONO = "user:703"


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    ids = []
    for enunciado in ("Questao erro texto s703?",
                      "Questao acerto texto s703?",
                      "Questao curadoria texto s703?",
                      "Questao arquivada texto s703?",
                      "Questao lixo texto s703?"):
        q = Question(owner_id=DONO, subject="Direito Constitucional",
                     topic="Art. 5", statement=enunciado,
                     option_a="A", option_b="B", option_c="C",
                     option_d="D", option_e="E", correct_option="A",
                     answer_verified=True, needs_review=False,
                     arquivada=False)
        db.add(q)
        db.commit()
        ids.append(q.id)
    tentativas = []
    for qid in ids:
        a = Attempt(owner_id=DONO, question_id=qid,
                    selected_option="A", is_correct=True,
                    elapsed_seconds=60,
                    created_at=AGORA - timedelta(hours=1))
        db.add(a)
        db.commit()
        tentativas.append(a.id)
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE questions SET needs_review='true' WHERE id=:i"),
            {"i": ids[2]})
        conn.execute(text(
            "UPDATE questions SET arquivada=' sim ' WHERE id=:i"),
            {"i": ids[3]})
        for aid, valor in zip(tentativas,
                              ("false", " sim ", "true", "true", "lixo")):
            conn.execute(text(
                "UPDATE attempts SET is_correct=:v WHERE id=:i"),
                {"v": valor, "i": aid})
    db.expire_all()
    return db, ids


def test_hoje_sem_curadoria_e_sem_acerto_inventado():
    db, _ids = _db()
    r = cockpit.hoje(db, DONO, agora=AGORA)
    ind = r["indicadores"]
    # so erro "false" + acerto " sim " pontuam; curadoria/arquivada
    # fora e lixo fora do total
    assert ind["tentativas"] == 2, ind
    assert ind["questoes_hoje"] == 2, ind
    assert ind["acerto_pct"] == 50, ind


if __name__ == "__main__":
    test_hoje_sem_curadoria_e_sem_acerto_inventado()
    print("S-703 OK")
