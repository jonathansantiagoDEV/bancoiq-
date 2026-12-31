import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from datetime import datetime
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import Attempt, Question, RevisaoEspacada
from app.services import revisao

def nova_db():
    eng = create_engine("sqlite://")
    Base.metadata.create_all(eng, tables=[Question.__table__, Attempt.__table__,
                                          RevisaoEspacada.__table__])
    db = sessionmaker(bind=eng)()
    q = Question(owner_id="user:1", subject="Direito Constitucional",
                 topic="Direitos fundamentais",
                 statement="Enunciado longo o bastante para responder?",
                 option_a="a", option_b="b", option_c="c", option_d="d",
                 option_e="e", correct_option="A", needs_review=False,
                 arquivada=False, answer_verified=True)
    db.add(q); db.commit(); db.refresh(q)
    return db, q

def linha_legada(db, q, vencimento_sql):
    db.execute(text(
        "INSERT INTO revisao_espacada (owner_id, question_id, etapa, "
        "vencimento, acertos_seguidos, erros, concluida, criado_em, "
        f"atualizado_em) VALUES ('user:1', :q, 0, {vencimento_sql}, "
        "0, 1, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"), {"q": q.id})
    db.commit(); db.expunge_all()

def test_vencimento_ilegivel_nao_derruba_a_fila():
    # vencimento legado em texto ilegivel estourava no processor
    # DateTime do ORM ao carregar a linha: a fila inteira (e o Hoje
    # que a chama) respondia 500 para sempre. Sem vencimento
    # provavel, a revisao conta como vencida (padrao do NULL).
    db, q = nova_db(); qid = q.id
    linha_legada(db, q, "'lixo'")
    fila = revisao.fila(db, "user:1", agora=datetime(2026, 12, 31, 12))
    assert fila["vencidas"] == 1, fila
    assert fila["questoes"][0]["id"] == qid
    # Acertar a vencida avanca a fila em vez de estourar no load.
    r = revisao.registrar_resultado(db, "user:1", qid, True,
                                    agora=datetime(2026, 12, 31, 12))
    assert r is not None and r["etapa"] == 1, r

def test_vencimento_texto_parseavel_vale_a_data():
    db, q = nova_db(); qid = q.id
    linha_legada(db, q, "'2027-01-15 00:00:00'")
    fila = revisao.fila(db, "user:1", agora=datetime(2026, 12, 31, 12))
    assert fila["vencidas"] == 0, fila
    assert fila["proxima"].startswith("2027-01-15"), fila
    # Acerto antes de vencer nao avanca (regra da fila intacta).
    r = revisao.registrar_resultado(db, "user:1", qid, True,
                                    agora=datetime(2026, 12, 31, 12))
    assert r is not None and r["etapa"] == 0, r
