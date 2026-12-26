import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from datetime import datetime, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import SessaoEstudo
from app.services import sessoes_estudo as svc

def _db():
    e=create_engine("sqlite://"); Base.metadata.create_all(e, tables=[SessaoEstudo.__table__])
    return sessionmaker(bind=e)()

def test_resumo_clampa_duracao_legada_e_nao_soma_semana_futura():
    db=_db(); agora=datetime(2026,12,26,15,0)  # sabado
    # legado >12h e negativo: clamp 43200 e 0
    db.add(SessaoEstudo(owner_id="d", status="encerrada", iniciado_em=agora-timedelta(hours=1), duracao_segundos=999999))
    db.add(SessaoEstudo(owner_id="d", status="encerrada", iniciado_em=agora-timedelta(hours=2), duracao_segundos=-5000))
    # sessao futura legada segue fora de tudo (S-167)
    db.add(SessaoEstudo(owner_id="d", status="encerrada", iniciado_em=datetime(2026,12,27,10,0), duracao_segundos=3600))
    db.commit()
    r=svc.resumo(db,"d",tz_offset_minutos=0,agora=agora)
    assert r["segundos_hoje"]==43200, r
    assert r["segundos_semana"]==43200, r
    assert r["segundos_total"]==43200, r
