"""S-556: erro legado com created_at no fim do calendario
(9999-12-31) derrubava garantir_fila/fila/Hoje com OverflowError:
o backfill somava 1 dia ao erro sem guarda (classe S-463 no
simulado). Uma tentativa suja = nenhuma revisao.

Data extrema vale ela mesma como vencimento (futura, nao vencida,
sem inventar data alem do calendario); erro antigo normal segue
entrando vencendo agora.
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s556-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Attempt, Base, Question, RevisaoEspacada  # noqa: E402
from app.services import revisao as rev  # noqa: E402

AGORA = datetime(2026, 12, 29, 12, 0)
EXTREMO = datetime(9999, 12, 31, 12, 0)


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    qids = []
    for enunciado, quando in (("Questao erro extremo?", EXTREMO),
                              ("Questao erro antigo?", AGORA - timedelta(days=5))):
        q = Question(owner_id="user:556",
                     subject="Direito Constitucional", topic="Art. 5",
                     statement=enunciado, option_a="A", option_b="B",
                     option_c="C", option_d="D", option_e="E",
                     correct_option="A", answer_verified=True)
        db.add(q)
        db.commit()
        db.add(Attempt(owner_id="user:556", question_id=q.id,
                       selected_option="B", is_correct=False,
                       created_at=quando))
        db.commit()
        qids.append(q.id)
    return db, qids


def test_erro_data_extrema_nao_derruba_fila():
    db, qids = _db()
    assert rev.garantir_fila(db, "user:556", AGORA) == 2
    linhas = {r.question_id: r for r in db.query(RevisaoEspacada).all()}
    # extrema: vencimento e a propria data (futura, nao vencida)
    assert linhas[qids[0]].vencimento == EXTREMO, linhas[qids[0]].vencimento
    # antiga normal: ja passou 1 dia, vence agora (regra S-248)
    assert linhas[qids[1]].vencimento == AGORA, linhas[qids[1]].vencimento
    fila = rev.fila(db, "user:556", AGORA)
    assert fila["total_fila"] == 2, fila
    assert fila["vencidas"] == 1, fila
    assert [q["id"] for q in fila["questoes"]] == [qids[1]], fila
    assert fila["proxima"] == EXTREMO.isoformat(), fila


if __name__ == "__main__":
    test_erro_data_extrema_nao_derruba_fila()
    print("S-556 OK")
