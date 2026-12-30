"""S-702: is_correct legado em texto no detalhe do topico
(cockpit.detalhe_topico): "false" lia True no ORM (bool cru) e
o erro sumia de erros_ids/erros_recentes (is_(False) cru tambem
nao casava o texto), a sessao sugerida tratava como acerto e
" sim " nao era reconhecido; lixo contava como respondida.
S-692 saneou o agregado de topicos; o detalhe ficou.

Leitura pelo CAST p/ texto: afirmativo/negativo explicito vale,
lixo nao prova acerto nem erro (questao segue nova)."""
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s702-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Attempt, Base, Question  # noqa: E402
from app.services import cockpit  # noqa: E402

AGORA = datetime(2026, 12, 30, 12, 0)
DONO = "user:702"


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    ids = []
    for enunciado in ("Questao erro texto s702?",
                      "Questao acerto texto s702?",
                      "Questao lixo texto s702?"):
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
                    selected_option="B", is_correct=False,
                    created_at=AGORA - timedelta(days=1))
        db.add(a)
        db.commit()
        tentativas.append(a.id)
    with engine.begin() as conn:
        for aid, valor in zip(tentativas, ("false", " sim ", "lixo")):
            conn.execute(text(
                "UPDATE attempts SET is_correct=:v WHERE id=:i"),
                {"v": valor, "i": aid})
    db.expire_all()
    return db, ids


def test_detalhe_erro_texto_nao_vira_acerto():
    db, ids = _db()
    d = cockpit.detalhe_topico(db, DONO, "Direito Constitucional",
                               "Art. 5", agora=AGORA)
    assert d is not None
    assert d["erros_ids"] == [ids[0]], d
    assert [e["question_id"] for e in d["erros_recentes"]] == [ids[0]], d
    # erro primeiro, depois a sem prova (lixo = nova), acerto por ultimo
    assert d["sessao_ids"] == [ids[0], ids[2], ids[1]], d


if __name__ == "__main__":
    test_detalhe_erro_texto_nao_vira_acerto()
    print("S-702 OK")
