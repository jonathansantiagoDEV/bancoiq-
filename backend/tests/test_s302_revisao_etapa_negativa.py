import os, sys
from datetime import datetime, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import Question, RevisaoEspacada
from app.services import revisao

def test_etapa_negativa_clampa_no_primeiro_intervalo():
    e = create_engine("sqlite://"); Base.metadata.create_all(e)
    db = sessionmaker(bind=e)(); agora = datetime(2026, 12, 26, 12, 0)
    q = Question(owner_id="aluno:t", subject="Direito Constitucional", topic="X",
                 nivel="medio", statement="Questao?", option_a="a", option_b="b",
                 option_c="c", option_d="d", option_e="e", correct_option="A",
                 answer_verified=True)
    db.add(q); db.flush()
    db.add(RevisaoEspacada(owner_id="aluno:t", question_id=q.id, etapa=-1,
                           vencimento=agora - timedelta(days=1)))
    db.commit()
    fila = revisao.fila(db, "aluno:t", agora=agora)
    itens = fila["questoes"]
    assert itens and itens[0]["intervalo_dias"] == 1, fila
    # acerto antes de vencer com etapa -2 tambem clampa
    linha = db.query(RevisaoEspacada).one()
    linha.etapa = -2; linha.vencimento = agora + timedelta(days=3); db.commit()
    r = revisao.registrar_resultado(db, "aluno:t", q.id, True, agora=agora)
    assert r["intervalo_dias"] == 1, r
