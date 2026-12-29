"""S-432: sessoes de estudo com datetime aware (Postgres
timestamptz, classe S-387/S-428), iniciado_em NULL legado e ISO
extremo do cliente.

- iniciado_em aware estourava TypeError em sessao_out/encerrar/
  resumo/iniciar (orfa) contra o agora ingenuo, e o ISO saia com
  "+00:00Z".
- iniciado_em NULL estourava no encerrar (fim < None): sem
  largada conhecida, duracao 0 e encerra.
- iniciado_em/encerrado_em do cliente nos extremos do calendario
  ("9999-12-31T23:59:59-03:00", "0001-01-01T00:00:00+03:00")
  passavam no fromisoformat e estouravam OverflowError no
  astimezone(UTC), que so capturava ValueError: 500 numa rota
  alcancavel pelo cliente. Fora da janela sa vale o servidor,
  como qualquer ISO invalido.
"""
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, SessaoEstudo  # noqa: E402
from app.services import sessoes_estudo as svc  # noqa: E402

AGORA = datetime(2026, 12, 28, 12, 0)
UTC = timezone.utc


def _db(status="em_andamento", iniciado=None, duracao=None):
    e = create_engine("sqlite://")
    Base.metadata.create_all(e)
    db = sessionmaker(bind=e, autoflush=False)()
    s = SessaoEstudo(owner_id="user:1", status=status,
                     iniciado_em=AGORA - timedelta(minutes=30),
                     pausas_segundos=0, duracao_segundos=duracao)
    db.add(s)
    db.commit()
    # como o Postgres timestamptz / legado NULL devolveria
    s.iniciado_em = iniciado
    return db, s


def test_sessao_out_e_encerrar_aware():
    db, s = _db(iniciado=(AGORA - timedelta(minutes=30)).replace(tzinfo=UTC))
    out = svc.sessao_out(s, AGORA)
    assert out["decorrido_segundos"] == 30 * 60, out
    assert "+00:00" not in (out["iniciado_em"] or ""), out
    encerrada = svc.encerrar(db, "user:1", s.id, agora=AGORA)
    assert encerrada.status == "encerrada", encerrada.status
    assert encerrada.duracao_segundos == 30 * 60, encerrada.duracao_segundos


def test_encerrar_iniciado_null():
    # schema legado: iniciado_em anulavel (o model atual e NOT NULL)
    e = create_engine("sqlite://")
    with e.begin() as c:
        c.execute(text(
            "CREATE TABLE sessoes_estudo (id INTEGER PRIMARY KEY, "
            "owner_id VARCHAR(120), client_id VARCHAR(64), "
            "tipo VARCHAR(30), disciplina VARCHAR(120), "
            "topico VARCHAR(160), status VARCHAR(20), "
            "iniciado_em DATETIME, encerrado_em DATETIME, "
            "pausas_segundos INTEGER, duracao_segundos INTEGER, "
            "meta_segundos INTEGER, criado_em DATETIME, "
            "atualizado_em DATETIME)"))
    Base.metadata.create_all(e)
    db = sessionmaker(bind=e)()
    s = SessaoEstudo(owner_id="user:1", status="em_andamento",
                     iniciado_em=None, pausas_segundos=0)
    db.add(s)
    db.commit()
    encerrada = svc.encerrar(db, "user:1", s.id, agora=AGORA)
    assert encerrada.status == "encerrada", encerrada.status
    assert encerrada.duracao_segundos == 0, encerrada.duracao_segundos


def test_resumo_aware():
    db, s = _db(status="encerrada",
                iniciado=(AGORA - timedelta(hours=1)).replace(tzinfo=UTC),
                duracao=3600)
    out = svc.resumo(db, "user:1", tz_offset_minutos=-180, agora=AGORA)
    assert out["segundos_hoje"] == 3600, out
    assert out["segundos_total"] == 3600, out


def test_iniciar_fecha_orfa_aware():
    db, orfa = _db(iniciado=(AGORA - timedelta(minutes=30)).replace(tzinfo=UTC))
    nova, retomada = svc.iniciar(db, "user:1", client_id="novo", agora=AGORA)
    assert not retomada and nova.status == "em_andamento", nova.status
    assert orfa.status == "abandonada", orfa.status
    assert orfa.duracao_segundos == 30 * 60, orfa.duracao_segundos


def test_iso_extremo_do_cliente_nao_estoura():
    for valor in ("9999-12-31T23:59:59-03:00",
                  "0001-01-01T00:00:00+03:00"):
        assert svc._parse_cliente(valor, AGORA) is None, valor
    db, _s = _db(iniciado=AGORA)
    nova, _retomada = svc.iniciar(
        db, "user:2", client_id="extremo",
        iniciado_em="9999-12-31T23:59:59-03:00", agora=AGORA)
    assert nova.iniciado_em == AGORA, nova.iniciado_em


if __name__ == "__main__":
    test_sessao_out_e_encerrar_aware()
    test_encerrar_iniciado_null()
    test_resumo_aware()
    test_iniciar_fecha_orfa_aware()
    test_iso_extremo_do_cliente_nao_estoura()
    print("S-432 OK")
