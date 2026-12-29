"""S-558: sessao encerrada legada com iniciado_em no inicio do
calendario (0001-01-01 00:30) derrubava o resumo do cronometro
(logo, o Hoje) com OverflowError ao converter para o dia local
do aluno (offset -180 empurra para antes do ano 1). S-432 cobriu
a data extrema vinda do cliente — a gravada ficou.

Sessao extrema conta no total (duracao real gravada), mas nao em
hoje/semana; sessao boa de hoje segue somando igual.
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s558-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, SessaoEstudo  # noqa: E402
from app.services import sessoes_estudo as ses  # noqa: E402

AGORA = datetime(2026, 12, 29, 12, 0)


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    db.add(SessaoEstudo(owner_id="user:558", status="encerrada",
                        iniciado_em=datetime(1, 1, 1, 0, 30),
                        encerrado_em=datetime(1, 1, 1, 1, 30),
                        duracao_segundos=3600))
    db.add(SessaoEstudo(owner_id="user:558", status="encerrada",
                        iniciado_em=AGORA - timedelta(hours=1),
                        encerrado_em=AGORA - timedelta(minutes=30),
                        duracao_segundos=1800))
    db.commit()
    return db


def test_resumo_data_minima_nao_derruba():
    db = _db()
    resumo = ses.resumo(db, "user:558", tz_offset_minutos=-180, agora=AGORA)
    assert resumo["segundos_total"] == 5400, resumo
    assert resumo["segundos_hoje"] == 1800, resumo
    assert resumo["segundos_semana"] == 1800, resumo
    assert resumo["sessoes_encerradas"] == 2, resumo


if __name__ == "__main__":
    test_resumo_data_minima_nao_derruba()
    print("S-558 OK")
