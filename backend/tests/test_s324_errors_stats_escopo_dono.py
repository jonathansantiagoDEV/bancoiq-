"""S-324 GRAVE: /errors e /stats juntavam Attempt x Question sem
escopo de dono da questao — attempt cruzado (legado/sync/importacao)
exponha enunciado privado de outra conta no quadro de erros e
contaminava as estatisticas (residual do S-277, so MCP corrigido).
Correcao: Question.owner_id nos donos visiveis nas 3 queries.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s324-")
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(_tmp, "t.db")
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app import main  # noqa: E402
from app.models import Attempt, Base, Question  # noqa: E402

DONO = "user:324"


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    propria = Question(owner_id=DONO, subject="Direito Constitucional",
                       topic="Direitos Fundamentais", nivel="medio",
                       correct_option="A", option_a="certa", option_b="b",
                       statement="Questao propria do dono marcador324?")
    alheia = Question(owner_id="user:999", subject="Direito Penal",
                      topic="Crimes", nivel="medio",
                      correct_option="A", option_a="certa", option_b="b",
                      statement="ENUNCIADO PRIVADO DE OUTRA CONTA marcador324?")
    db.add_all([propria, alheia])
    db.flush()
    db.add_all([
        Attempt(owner_id=DONO, question_id=propria.id, is_correct=False,
                elapsed_seconds=10),
        Attempt(owner_id=DONO, question_id=alheia.id, is_correct=False,
                elapsed_seconds=99),
    ])
    db.commit()
    return db


def test_errors_nao_expoe_questao_alheia():
    db = _db()
    out = main.errors(request=None, preset="", aluno=DONO, db=db)
    texto = str(out)
    assert "PRIVADO" not in texto, texto
    assert "propria" in texto, texto


def test_stats_nao_conta_questao_alheia():
    db = _db()
    out = main.stats(request=None, preset="", aluno=DONO, db=db)
    assert out.attempts == 1, out
    assert all(s.subject != "Direito Penal" for s in out.by_subject), out
    assert out.avg_seconds == 10, out
