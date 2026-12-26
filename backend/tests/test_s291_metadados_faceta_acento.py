import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import Question
from app.services import metadados
def _db():
    e=create_engine("sqlite://"); Base.metadata.create_all(e, tables=[Question.__table__])
    return sessionmaker(bind=e)()
def test_faceta_funde_acento_caixa_e_filtro_casa_sem_acento():
    db=_db()
    for orgao in ("São Paulo","Sao Paulo","são  paulo"):
        db.add(Question(owner_id="d", statement="q", subject="Adm", orgao=orgao, fonte="oficial_fcc", exam_board="FCC", needs_review=False, arquivada=False))
    db.add(Question(owner_id="d", statement="q2", subject="Adm", orgao="Recife", fonte="oficial_fcc", exam_board="fcc", needs_review=False, arquivada=False))
    db.commit()
    f=metadados.facetas(db,"d",{})
    orgaos=[i for i in f["orgaos"] if i["questoes"]==3]
    assert len(orgaos)==1, f["orgaos"]
    bancas=[i for i in f["bancas"] if i["questoes"]==4]
    assert len(bancas)==1, f["bancas"]
    f2=metadados.facetas(db,"d",{"orgao":"sao paulo"})
    assert f2["total"]==3, f2
