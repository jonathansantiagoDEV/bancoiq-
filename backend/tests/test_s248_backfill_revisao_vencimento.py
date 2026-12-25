"""S-248: backfill da revisao espacada vence na hora, nao em 1 dia.

garantir_fila usava min(erro + 1 dia, agora): erro recente entrava ja
vencido (quebra o espacamento 1/3/7/15) e erro antigo gravava
vencimento no passado. A regra documentada e max(erro + 1 dia, agora):
vence 1 dia apos o erro, ou agora se esse prazo ja passou. E o contador
de erros da linha nova conta os erros reais do historico, nao 1 fixo.
"""
import os
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.database import Base  # noqa: E402
from app.models import Attempt, Question, RevisaoEspacada  # noqa: E402
from app.services import revisao  # noqa: E402

DONO = "aluno:teste"
AGORA = datetime(2026, 12, 25, 15, 0, 0)


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    qs = []
    for i in range(2):
        q = Question(owner_id=DONO, subject="Direito Constitucional",
                     topic="Fundamentais", nivel="medio",
                     statement=f"Questao valida {i}?",
                     option_a="certa", option_b="b", option_c="c",
                     option_d="d", option_e="e", correct_option="A",
                     answer_verified=True)
        db.add(q)
        qs.append(q)
    db.commit()
    return db, qs


def _erro(db, q, quando):
    db.add(Attempt(owner_id=DONO, question_id=q.id, selected_option="B",
                   is_correct=False, created_at=quando))


def test_erro_recente_entra_vencendo_em_um_dia_e_conta_erros():
    db, (q1, q2) = _db()
    # 3 erros legados sem linha na fila, ultimo ha 1h
    for h in (5, 3, 1):
        _erro(db, q1, AGORA - timedelta(hours=h))
    # erro antigo (5 dias): prazo de 1 dia ja passou, vence agora
    _erro(db, q2, AGORA - timedelta(days=5))
    db.commit()
    assert revisao.garantir_fila(db, DONO, agora=AGORA) == 2
    l1 = db.query(RevisaoEspacada).filter_by(
        owner_id=DONO, question_id=q1.id).one()
    assert l1.vencimento == AGORA - timedelta(hours=1) + timedelta(days=1), \
        l1.vencimento
    assert l1.erros == 3, l1.erros
    l2 = db.query(RevisaoEspacada).filter_by(
        owner_id=DONO, question_id=q2.id).one()
    assert l2.vencimento == AGORA, l2.vencimento
    assert l2.erros == 1, l2.erros
    fila = revisao.fila(db, DONO, agora=AGORA)
    assert fila["vencidas"] == 1, fila  # so a antiga; a recente volta amanha


if __name__ == "__main__":
    test_erro_recente_entra_vencendo_em_um_dia_e_conta_erros()
    print("s248 ok")
