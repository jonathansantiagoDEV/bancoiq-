import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import BancoUsuario, Question, User
from app import mcp_connector as mcp
def test_busca_avisa_janela_truncada():
    e=create_engine("sqlite://"); Base.metadata.create_all(e, tables=[Question.__table__, BancoUsuario.__table__, User.__table__])
    db=sessionmaker(bind=e)()
    u=User(email="a@b.com", name="A", password_hash="x"); db.add(u); db.commit(); db.refresh(u)
    db.add(BancoUsuario(owner_id=f"user:{u.id}", base_ativada=False))
    # alvo antigo fora da janela de 3000 recentes
    db.add(Question(owner_id=f"user:{u.id}", subject="Adm", topic="x", statement="alvo raro xyz", option_a="a", option_b="b", correct_option="A", answer_verified=True, needs_review=False, arquivada=False))
    for i in range(3005):
        db.add(Question(owner_id=f"user:{u.id}", subject="Adm", topic="x", statement=f"questao comum {i}", option_a="a", option_b="b", correct_option="A", answer_verified=True, needs_review=False, arquivada=False))
    db.commit()
    r=mcp._ferramenta_questoes(db,u,{"texto":"alvo raro xyz","limite":10})
    assert r["total_retornado"]==0, r
    assert r.get("janela_truncada") is True, r
    assert r.get("aviso"), r
