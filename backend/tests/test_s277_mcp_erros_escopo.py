import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app import mcp_connector
from app.models import Attempt, Base, Question, User
def test_erro_de_questao_de_outra_conta_nao_sai():
    e=create_engine("sqlite://"); Base.metadata.create_all(e)
    db=sessionmaker(bind=e)()
    u=User(email="t@e.com",name="T",password_hash="x"); db.add(u); db.flush()
    minha=Question(owner_id=f"user:{u.id}",subject="Adm",topic="Atos",
      statement="minha questao",option_a="a",option_b="b",correct_option="A",
      answer_verified=True,needs_review=False,arquivada=False,explanation="ok")
    alheia=Question(owner_id="user:999",subject="Segredo",topic="x",
      statement="questao privada alheia",option_a="a",option_b="b",correct_option="A",
      answer_verified=True,needs_review=False,arquivada=False,explanation="segredo")
    db.add_all([minha,alheia]); db.flush()
    for q in (minha,alheia):
        db.add(Attempt(owner_id=f"user:{u.id}",question_id=q.id,
                       selected_option="B",is_correct=False))
    db.commit()
    out=mcp_connector._ferramenta_erros(db,u,{})
    textos=[e.get("enunciado","") for e in out["erros"]]
    assert textos==["minha questao"], textos
