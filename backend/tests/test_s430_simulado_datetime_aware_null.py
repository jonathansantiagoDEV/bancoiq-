"""S-430: simulado com datetime aware (Postgres timestamptz, classe
S-387/S-428) e iniciado_em NULL legado nao pode derrubar a prova.

iniciado_em/prazo_em aware comparados/subtraidos do agora ingenuo
(utcnow) estouravam TypeError em resumo/atual/entregar, e o ISO saia
com "+00:00Z". iniciado_em NULL estourava na entrega manual
(agora - None): sem largada conhecida, tempo usado e 0.
"""
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, Simulado  # noqa: E402
from app.services import simulado  # noqa: E402

AGORA = datetime(2026, 12, 28, 12, 0)
UTC = timezone.utc


def _db(iniciado, prazo):
    e = create_engine("sqlite://")
    Base.metadata.create_all(e)
    db = sessionmaker(bind=e, autoflush=False)()
    s = Simulado(owner_id="user:1", status="em_andamento",
                 iniciado_em=AGORA - timedelta(hours=1),
                 prazo_em=AGORA + timedelta(hours=2),
                 duracao_segundos=3 * 60 * 60, composicao="{}")
    db.add(s)
    db.commit()
    # como o Postgres timestamptz / legado NULL devolveria: o valor
    # fica so na identidade, sem flush (autoflush=False)
    s.iniciado_em = iniciado
    s.prazo_em = prazo
    return db, s


def test_resumo_e_atual_aware():
    db, s = _db((AGORA - timedelta(hours=1)).replace(tzinfo=UTC),
                (AGORA + timedelta(hours=2)).replace(tzinfo=UTC))
    out = simulado.resumo(db, s, AGORA)
    assert out["restante_segundos"] == 2 * 60 * 60, out
    assert "+00:00" not in (out["prazo_em"] or ""), out
    assert "+00:00" not in (out["iniciado_em"] or ""), out
    atual = simulado.atual(db, "user:1", AGORA)
    assert atual is not None and atual.status == "em_andamento", atual


def test_atual_aware_vencido_entrega_sozinho():
    db, s = _db((AGORA - timedelta(hours=4)).replace(tzinfo=UTC),
                (AGORA - timedelta(hours=1)).replace(tzinfo=UTC))
    atual = simulado.atual(db, "user:1", AGORA)
    assert atual.status == "entregue" and atual.tempo_esgotado, atual.status
    assert atual.tempo_usado_segundos == 3 * 60 * 60, atual.tempo_usado_segundos


def test_entregar_aware_e_agora_aware():
    db, s = _db((AGORA - timedelta(hours=1)).replace(tzinfo=UTC),
                (AGORA + timedelta(hours=2)).replace(tzinfo=UTC))
    entregue = simulado.entregar(db, s, AGORA.replace(tzinfo=UTC))
    assert entregue.status == "entregue", entregue.status
    assert entregue.tempo_usado_segundos == 60 * 60, entregue.tempo_usado_segundos


def test_entregar_iniciado_null():
    # schema legado: iniciado_em anulavel (o model atual e NOT NULL)
    e = create_engine("sqlite://")
    with e.begin() as c:
        c.execute(text(
            "CREATE TABLE simulados (id INTEGER PRIMARY KEY, "
            "owner_id VARCHAR(120), status VARCHAR(20), "
            "iniciado_em DATETIME, prazo_em DATETIME, "
            "entregue_em DATETIME, duracao_segundos INTEGER, "
            "tempo_usado_segundos INTEGER, tempo_esgotado BOOLEAN, "
            "nota INTEGER, nota_maxima INTEGER, acertos_gerais INTEGER, "
            "total_gerais INTEGER, acertos_especificos INTEGER, "
            "total_especificos INTEGER, composicao TEXT)"))
    Base.metadata.create_all(e)
    db = sessionmaker(bind=e)()
    s = Simulado(owner_id="user:1", status="em_andamento",
                 iniciado_em=None, prazo_em=AGORA + timedelta(hours=2),
                 duracao_segundos=3 * 60 * 60, composicao="{}")
    db.add(s)
    db.commit()
    entregue = simulado.entregar(db, s, AGORA)
    assert entregue.status == "entregue", entregue.status
    assert entregue.tempo_usado_segundos == 0, entregue.tempo_usado_segundos


if __name__ == "__main__":
    test_resumo_e_atual_aware()
    test_atual_aware_vencido_entrega_sozinho()
    test_entregar_aware_e_agora_aware()
    test_entregar_iniciado_null()
    print("S-430 OK")
