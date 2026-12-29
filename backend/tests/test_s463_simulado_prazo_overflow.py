"""S-463: iniciado_em extremo (9999-12-31, legado/corrompido) +
duracao estourava OverflowError em prazo_efetivo().

iniciado + timedelta(seconds=duracao) passa do datetime.max e a
excecao derrubava resumo/detalhe/historico e as rotas que comparam
o prazo (GET/responder/entregar) com 500, para sempre. O teto que
nao cabe no calendario vale o prazo gravado; prova normal segue
com o teto iniciado+duracao.
"""
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, Simulado  # noqa: E402
from app.services import simulado  # noqa: E402

EXTREMO = datetime(9999, 12, 31, 23, 0)
AGORA = datetime(2026, 12, 29, 12, 0)


def _db(iniciado, prazo, duracao=10800):
    e = create_engine("sqlite://")
    Base.metadata.create_all(e)
    db = sessionmaker(bind=e)()
    s = Simulado(owner_id="user:1", status="em_andamento",
                 iniciado_em=iniciado, prazo_em=prazo,
                 duracao_segundos=duracao)
    db.add(s)
    db.commit()
    return db, s


def test_prazo_efetivo_iniciado_extremo_nao_estoura():
    _, s = _db(EXTREMO, EXTREMO)
    assert simulado.prazo_efetivo(s) == EXTREMO


def test_resumo_iniciado_extremo_nao_derruba():
    db, s = _db(EXTREMO, EXTREMO)
    r = simulado.resumo(db, s, AGORA)
    assert r["restante_segundos"] == 10800, r  # clampado na duracao


def test_teto_normal_segue_valendo():
    prazo_longo = AGORA + timedelta(hours=9)
    _, s = _db(AGORA, prazo_longo)
    assert simulado.prazo_efetivo(s) == AGORA + timedelta(hours=3)


if __name__ == "__main__":
    test_prazo_efetivo_iniciado_extremo_nao_estoura()
    test_resumo_iniciado_extremo_nao_derruba()
    test_teto_normal_segue_valendo()
    print("S-463 OK")
