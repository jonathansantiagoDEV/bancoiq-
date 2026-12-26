import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import SessaoEstudo
from app.services import sessoes_estudo as svc

def test_client_id_longo_nao_colide_nem_perde_idempotencia():
    e = create_engine("sqlite://")
    Base.metadata.create_all(e, tables=[SessaoEstudo.__table__])
    db = sessionmaker(bind=e)()
    a, ret_a = svc.iniciar(db, "d", client_id="a" * 64 + "-primeira"); db.commit()
    svc.encerrar(db, "d", a.id); db.commit()
    b, ret_b = svc.iniciar(db, "d", client_id="a" * 64 + "-segunda-diferente"); db.commit()
    assert b.id != a.id and ret_b is False and b.status == "em_andamento", (a.id, b.id, ret_b)
    b2, ret_b2 = svc.iniciar(db, "d", client_id="a" * 64 + "-segunda-diferente")
    assert b2.id == b.id and ret_b2 is True
    assert db.query(SessaoEstudo).count() == 2
