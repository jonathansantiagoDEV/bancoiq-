import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from datetime import datetime, timedelta
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import (Attempt, Question, RevisaoEspacada, Simulado,
                        SimuladoQuestao)
from app.services import simulado as simulado_svc

AGORA = datetime(2026, 12, 31, 12)

def nova_db():
    eng = create_engine("sqlite://")
    Base.metadata.create_all(
        eng, tables=[Question.__table__, Attempt.__table__,
                     RevisaoEspacada.__table__, Simulado.__table__,
                     SimuladoQuestao.__table__])
    db = sessionmaker(bind=eng)()
    for i in (1, 2):
        db.add(Question(
            owner_id="user:1", subject="Direito Constitucional",
            topic="Fundamentos",
            statement=f"Enunciado numero {i} longo o bastante?",
            option_a="a", option_b="b", option_c="c", option_d="d",
            option_e="e", correct_option="A", needs_review=False,
            arquivada=False, answer_verified=True, fonte="oficial_fcc"))
    db.commit()
    # created_at legado ilegivel nas questoes (padrao S-744).
    db.execute(text("UPDATE questions SET created_at='lixo'"))
    db.commit(); db.expunge_all()
    return db

def test_montar_nao_500_com_created_at_legado_da_questao():
    # montar carregava a Question inteira: uma linha legada com
    # created_at ilegivel derrubava a montagem do simulado (500)
    # mesmo com gabarito verificado e questao respondivel.
    db = nova_db()
    escolhidas, composicao = simulado_svc.montar(
        db, "user:1", "user:1", formato="generico")
    assert len(escolhidas) == 2, composicao
    assert composicao["total"] == 2, composicao

def test_detalhe_e_entrega_nao_500_com_created_at_legado():
    # Mesma classe em _itens: detalhe/entrega de prova ja montada
    # estouravam no load da questao e o aluno nao entregava.
    db = nova_db()
    qid = db.query(Question.id).order_by(Question.id).first()[0]
    sim = Simulado(owner_id="user:1", status="em_andamento",
                   iniciado_em=AGORA - timedelta(hours=1),
                   prazo_em=AGORA + timedelta(hours=2),
                   duracao_segundos=3 * 60 * 60, total_gerais=1,
                   total_especificos=0, nota_maxima=1, composicao="{}")
    db.add(sim); db.flush()
    db.add(SimuladoQuestao(simulado_id=sim.id, question_id=qid, ordem=1,
                           bloco="gerais", peso=1, resposta="A",
                           marcada_revisar=False))
    db.commit(); db.expunge_all()
    sim = db.query(Simulado).first()
    detalhe = simulado_svc.detalhe(db, sim, agora=AGORA)
    assert detalhe["total"] == 1, detalhe
    assert "correct_option" not in detalhe["questoes"][0], detalhe
    entregue = simulado_svc.entregar(db, sim, agora=AGORA)
    assert entregue.status == "entregue"
    assert entregue.nota == 1 and entregue.acertos_gerais == 1
    assert db.query(Attempt).count() == 1
