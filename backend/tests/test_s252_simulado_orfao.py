"""S-252: dois em_andamento do mesmo dono (corrida ou reivindicar):
atual() so olhava o mais novo; ao fechar ele, o orfao ressuscitava ou
era auto-entregue em branco (Attempt/revisao/nota 0 que o aluno nunca
fez). Orfao fecha como abandonado, sem tentativa; unico vencido segue
auto-entregando e unico vigente segue retomando."""
import os, sys
from datetime import datetime, timedelta
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("DATABASE_URL", "sqlite://")
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import Attempt, Question, RevisaoEspacada, Simulado, SimuladoQuestao
from app.services import simulado as sim

T0 = datetime(2026, 12, 25, 12, 0)
DONO = "aluno:teste"

def _db():
    e = create_engine("sqlite://"); Base.metadata.create_all(e)
    return sessionmaker(bind=e)()

def _questoes(db, n=3):
    qs=[]
    for i in range(n):
        q=Question(owner_id="local-dev", subject="Constitucional", topic="X",
                   statement=f"Questao valida numero {i} com enunciado longo o bastante",
                   option_a="a", option_b="b", option_c="c", option_d="d", option_e="e",
                   correct_option="A")
        db.add(q); qs.append(q)
    db.commit(); return qs

def _sim(db, qs, inicio, horas=3):
    s=Simulado(owner_id=DONO, status="em_andamento", iniciado_em=inicio,
               prazo_em=inicio+timedelta(hours=horas), duracao_segundos=horas*3600,
               total_gerais=len(qs), total_especificos=0, nota_maxima=len(qs))
    db.add(s); db.flush()
    for i,q in enumerate(qs,1):
        db.add(SimuladoQuestao(simulado_id=s.id, question_id=q.id, ordem=i, bloco="gerais", peso=1))
    db.commit(); return s

def test_orfao_nao_ressuscita_nem_entrega_em_branco():
    db=_db(); qs=_questoes(db)
    velho=_sim(db,qs,T0); novo=_sim(db,qs,T0+timedelta(hours=1))
    assert sim.atual(db,DONO,T0+timedelta(hours=2)).id==novo.id
    novo.status="abandonado"; db.commit()
    assert sim.atual(db,DONO,T0+timedelta(hours=5)) is None
    db.refresh(velho); assert velho.status=="abandonado", velho.status
    assert db.query(Attempt).count()==0
    assert db.query(RevisaoEspacada).count()==0

def test_unico_vencido_auto_entrega_e_vigente_retoma():
    db=_db(); qs=_questoes(db)
    s=_sim(db,qs,T0)
    assert sim.atual(db,DONO,T0+timedelta(hours=1)).id==s.id
    entregue=sim.atual(db,DONO,T0+timedelta(hours=4))
    assert entregue.id==s.id and entregue.status=="entregue"

if __name__=="__main__":
    test_orfao_nao_ressuscita_nem_entrega_em_branco()
    test_unico_vencido_auto_entrega_e_vigente_retoma()
    print("s252 ok")
