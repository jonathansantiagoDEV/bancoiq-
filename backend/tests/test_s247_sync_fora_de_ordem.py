"""S-247 GRAVE: sync offline fora de ordem regride a revisao espacada.

Tentativa antiga que chega tarde (respondida offline antes, sincronizada
depois de um acerto posterior) chamava registrar_resultado com a data
velha: erro antigo resetava etapa/vencimento/erros e o card de erro,
desfazendo o avanco. E garantir_fila escolhia a "ultima" tentativa por
id (ordem de chegada), nao por created_at (ordem em que respondeu).

Regra: tentativa fica no historico, mas resultado com tentativa
posterior ja registrada nao mexe em fila nem card; ultima tentativa
e pela data da resposta (desempate pelo id).
"""
import os
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.database import Base  # noqa: E402
from app.models import Attempt, ItemRevisao, Question, RevisaoEspacada  # noqa: E402
from app.services import offline, revisao  # noqa: E402

DONO = "aluno:teste"
T0 = datetime(2026, 12, 20, 10, 0, 0)


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    q = Question(owner_id=DONO, subject="Direito Constitucional",
                 topic="Fundamentais", nivel="medio",
                 statement="Questao valida?",
                 option_a="certa", option_b="b", option_c="c",
                 option_d="d", option_e="e", correct_option="A",
                 answer_verified=True)
    db.add(q)
    db.commit()
    return db, q


def _responder(db, q, letra, quando, client_id):
    return offline.registrar_resposta(
        db, DONO,
        {"question_id": q.id, "selected_option": letra,
         "client_id": client_id,
         "respondido_em": quando.isoformat() + "Z"},
        agora=quando + timedelta(days=30))


def test_erro_antigo_tardio_nao_regride_fila_nem_card():
    db, q = _db()
    # erro em T0: entra na fila etapa 0, card etapa 0
    _responder(db, q, "B", T0, "s247-erro-0001")
    db.commit()
    # acerto vencido em T0+2d: avanca fila e card para etapa 1
    _responder(db, q, "A", T0 + timedelta(days=2), "s247-acerto-01")
    db.commit()
    linha = db.query(RevisaoEspacada).filter_by(
        owner_id=DONO, question_id=q.id).one()
    assert (linha.etapa, linha.erros) == (1, 1), (linha.etapa, linha.erros)
    vencimento = linha.vencimento
    # erro respondido em T0+1d so sincroniza agora: historico sim,
    # regressao nao
    r = _responder(db, q, "B", T0 + timedelta(days=1), "s247-tardio-01")
    db.commit()
    assert r["status"] == "sincronizada" and r["is_correct"] is False, r
    assert db.query(Attempt).filter_by(owner_id=DONO).count() == 3
    db.expire_all()
    linha = db.query(RevisaoEspacada).filter_by(
        owner_id=DONO, question_id=q.id).one()
    assert (linha.etapa, linha.erros, linha.concluida) == (1, 1, False), \
        (linha.etapa, linha.erros, linha.concluida)
    assert linha.vencimento == vencimento, linha.vencimento
    card = db.query(ItemRevisao).filter_by(
        owner_id=DONO, tipo="erro", ref=str(q.id)).one()
    assert (card.etapa, card.concluido) == (1, False), \
        (card.etapa, card.concluido)


def test_garantir_fila_ultima_pela_data_nao_pela_chegada():
    db, q = _db()
    # questao 1: acerto posterior gravado primeiro, erro antigo depois
    # (chegada fora de ordem) -> ultima pela data e o acerto, sem fila
    db.add(Attempt(owner_id=DONO, question_id=q.id, selected_option="A",
                   is_correct=True, created_at=T0 + timedelta(days=5)))
    db.add(Attempt(owner_id=DONO, question_id=q.id, selected_option="B",
                   is_correct=False, created_at=T0))
    # questao 2: erro posterior gravado primeiro, acerto antigo depois
    # -> ultima pela data e o erro, entra na fila
    db.add(Attempt(owner_id=DONO, question_id=q.id + 100,
                   selected_option="B", is_correct=False,
                   created_at=T0 + timedelta(days=5)))
    db.add(Attempt(owner_id=DONO, question_id=q.id + 100,
                   selected_option="A", is_correct=True, created_at=T0))
    db.commit()
    revisao.garantir_fila(db, DONO, agora=T0 + timedelta(days=10))
    na_fila = {r.question_id for r in db.query(RevisaoEspacada)
               .filter_by(owner_id=DONO).all()}
    assert na_fila == {q.id + 100}, na_fila
