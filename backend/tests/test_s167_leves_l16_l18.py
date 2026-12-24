"""S-167 (reauditoria leves L16+L18).

L16: dado legado fora do tipo em _materias_da_conta — materias/bloco.materias
como string era iterado caractere a caractere (cada letra virava "materia");
_sem_tz removia o fuso sem converter (instante deslocado pelo offset).
L18: iniciar sessao com client_id novo com outra aberta criava segunda
sessao em_andamento (antiga orfa para sempre); resumo somava sessao
encerrada com iniciado_em no futuro.
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("SEED_ACERVO", "false")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.models import Base, SessaoEstudo, User  # noqa: E402
from app.services import cockpit, sessoes_estudo  # noqa: E402


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine, tables=[User.__table__,
                                             SessaoEstudo.__table__])
    return sessionmaker(bind=engine)()


def test_l16_materias_string_nao_vira_letras():
    db = _db()
    db.add(User(id=1, email="a@b.c", password_hash="x",
                concurso_json=json.dumps(
        {"materias": "Portugues",
         "blocos": [{"materias": "Matematica"},
                    {"materias": [{"nome": "Historia"}, 42, None, ""]},
                    "lixo"]})) )
    db.commit()
    assert cockpit._materias_da_conta(db, "user:1") == [
        "Portugues", "Matematica", "Historia"]


def test_l16_sem_tz_converte_para_utc():
    aware = datetime(2026, 12, 24, 12, 0,
                     tzinfo=timezone(timedelta(hours=-3)))
    assert cockpit._sem_tz(aware) == datetime(2026, 12, 24, 15, 0)
    ingenuo = datetime(2026, 12, 24, 12, 0)
    assert cockpit._sem_tz(ingenuo) == ingenuo
    assert cockpit._sem_tz(None) is None


def test_l18_iniciar_novo_abandona_aberta_antiga():
    db = _db()
    agora = datetime(2026, 12, 24, 15, 0)
    antiga, retomada = sessoes_estudo.iniciar(
        db, "user:1", client_id="web-1", agora=agora)
    assert not retomada
    nova, retomada = sessoes_estudo.iniciar(
        db, "user:1", client_id="web-2", agora=agora + timedelta(hours=1))
    assert not retomada and nova.id != antiga.id
    abertas = (db.query(SessaoEstudo)
               .filter_by(owner_id="user:1", status="em_andamento").all())
    assert [s.id for s in abertas] == [nova.id]
    db.refresh(antiga)
    assert antiga.status == "abandonada"
    assert antiga.encerrado_em == agora + timedelta(hours=1)
    # idempotencia do client_id novo segue valendo
    de_novo, retomada = sessoes_estudo.iniciar(
        db, "user:1", client_id="web-2", agora=agora + timedelta(hours=2))
    assert retomada and de_novo.id == nova.id


def test_l18_resumo_ignora_encerrada_no_futuro():
    db = _db()
    agora = datetime(2026, 12, 24, 15, 0)
    db.add_all([
        SessaoEstudo(owner_id="user:1", client_id="ok", status="encerrada",
                     iniciado_em=agora - timedelta(hours=2),
                     encerrado_em=agora - timedelta(hours=1),
                     duracao_segundos=3600),
        SessaoEstudo(owner_id="user:1", client_id="futuro",
                     status="encerrada",
                     iniciado_em=agora + timedelta(days=1),
                     encerrado_em=agora + timedelta(days=1, hours=1),
                     duracao_segundos=7200),
    ])
    db.commit()
    r = sessoes_estudo.resumo(db, "user:1", agora=agora)
    assert r["segundos_total"] == 3600
    assert r["segundos_hoje"] == 3600
    assert r["sessoes_encerradas"] == 1
