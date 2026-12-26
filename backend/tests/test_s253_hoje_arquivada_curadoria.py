"""S-253: indicadores do Hoje contavam tentativa de questao arquivada
ou em curadoria (query sem join), divergindo de /stats (S-173) e das
disciplinas da mesma resposta."""
import os, sys
from datetime import datetime
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("DATABASE_URL", "sqlite://")
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import Attempt, Question
from app.services import cockpit

T0=datetime(2026,12,25,15,0); DONO="aluno:teste"

def test_indicadores_so_questao_valida():
    e=create_engine("sqlite://"); Base.metadata.create_all(e)
    db=sessionmaker(bind=e)()
    for i,kw in enumerate([{}, {"arquivada":True}, {"needs_review":True}]):
        q=Question(owner_id="local-dev", subject="Direito Constitucional",
                   topic="Direitos Fundamentais",
                   statement=f"Questao valida numero {i} com enunciado longo o bastante",
                   option_a="a",option_b="b",option_c="c",option_d="d",option_e="e",
                   correct_option="A", **kw)
        db.add(q); db.flush()
        db.add(Attempt(owner_id=DONO, question_id=q.id, selected_option="A",
                       is_correct=True, elapsed_seconds=60, created_at=T0))
    db.commit()
    out=cockpit.hoje(db,DONO,agora=T0)
    ind=out["indicadores"]
    assert ind["tentativas"]==1, ind
    assert ind["questoes_hoje"]==1, ind
    assert ind["minutos_semana"]==1, ind

if __name__=="__main__":
    test_indicadores_so_questao_valida(); print("s253 ok")
