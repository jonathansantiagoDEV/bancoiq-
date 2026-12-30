"""S-705: flags legadas em texto no retry offline (duplicada em
offline.registrar_resposta): is_correct="false" gravado lia True
no ORM e o reenvio devolvia acerto inventado; e questao que
entrou em Curadoria (needs_review="true")/arquivada depois da
tentativa ainda revelava o gabarito no retry, pois so
answer_verified era conferido (pelo CAST, S-654).

Leitura pelo CAST p/ texto: negativo explicito vale False,
lixo vale None; curadoria/arquivada afirmativa nao revela
gabarito nem marca verificado, sem apagar a tentativa."""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s705-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Attempt, Base, Question  # noqa: E402
from app.services import offline  # noqa: E402

DONO = "user:705"


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    ids = []
    for enunciado in ("Questao curadoria retry s705?",
                      "Questao boa retry s705?"):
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
    for n, qid in enumerate(ids, 1):
        a = Attempt(owner_id=DONO, question_id=qid,
                    client_id=f"s705-cliente-{n}",
                    selected_option="B", is_correct=False)
        db.add(a)
        db.commit()
        tentativas.append(a.id)
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE questions SET needs_review='true',"
            " answer_verified='true' WHERE id=:i"), {"i": ids[0]})
        conn.execute(text(
            "UPDATE questions SET needs_review='false',"
            " arquivada='false', answer_verified=' sim ' WHERE id=:i"),
            {"i": ids[1]})
        conn.execute(text(
            "UPDATE attempts SET is_correct='false' WHERE id=:i"),
            {"i": tentativas[0]})
        conn.execute(text(
            "UPDATE attempts SET is_correct=' sim ' WHERE id=:i"),
            {"i": tentativas[1]})
    db.expire_all()
    return db, ids


def _retry(db, qid, client_id):
    return offline.registrar_resposta(db, DONO, {
        "client_id": client_id, "question_id": qid,
        "selected_option": "B"})


def test_duplicada_curadoria_nao_revela_nem_inventa_acerto():
    db, ids = _db()
    r = _retry(db, ids[0], "s705-cliente-1")
    assert r["status"] == "duplicada", r
    assert r["is_correct"] is False, r
    assert r["answer_verified"] is False, r
    assert r["correct_option"] is None, r
    # boa verificada em texto segue revelando no retry
    r2 = _retry(db, ids[1], "s705-cliente-2")
    assert r2["status"] == "duplicada", r2
    assert r2["is_correct"] is True, r2
    assert r2["answer_verified"] is True, r2
    assert r2["correct_option"] == "A", r2


if __name__ == "__main__":
    test_duplicada_curadoria_nao_revela_nem_inventa_acerto()
    print("S-705 OK")
