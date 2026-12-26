import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import BancoUsuario, Question
from app.services import banco
def test_total_nao_conta_copia_pessoal_e_da_base_duas_vezes():
    e=create_engine("sqlite://"); Base.metadata.create_all(e, tables=[Question.__table__, BancoUsuario.__table__])
    db=sessionmaker(bind=e)()
    db.add(BancoUsuario(owner_id="user:1", base_ativada=True))
    db.add(Question(owner_id="user:1", statement="Qual o prazo da LAI?", needs_review=False, arquivada=False))
    db.add(Question(owner_id="local-dev", statement="qual o prazo da lai", needs_review=False, arquivada=False))
    db.add(Question(owner_id="local-dev", statement="Outra questao?", needs_review=False, arquivada=False))
    db.commit()
    s=banco.status(db,"user:1")
    assert s["questoes_pessoais"]==1 and s["questoes_base"]==2, s
    assert s["total"]==2, s
