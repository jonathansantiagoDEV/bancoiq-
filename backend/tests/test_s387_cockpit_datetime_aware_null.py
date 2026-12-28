"""S-387: cockpit com datetime aware (Postgres timestamptz, o
_sem_tz existe por isso) e vencimento NULL legado.

- registrar_acerto comparava vencimento cru com agora ingenuo:
  aware quebrava (TypeError) e NULL quebrava; concluir_item ja
  tolerava NULL, mas nao aware. NULL = sem data, nao bloqueia
  (mesma leitura do concluir_item).
- _dados_topicos ordenava revisao por vencimento asc: NULL vem
  primeiro no SQLite e por ultimo no Postgres, entao a copia
  duplicada (S-343/S-378) ativa sem data escondia a copia ativa
  vencida conforme o banco. NULL ordena por ultimo sempre.
- hoje() somava segundos da semana comparando created_at aware
  com semana ingenua (questoes_hoje ja usava _sem_tz).
"""
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import (Attempt, BancoUsuario, Base, ItemRevisao,  # noqa: E402
                        Question, RevisaoEspacada)
from app.services import cockpit  # noqa: E402

AGORA = datetime(2026, 12, 28, 12, 0)
UTC = timezone.utc


def _db(autoflush=True):
    e = create_engine("sqlite://")
    Base.metadata.create_all(e)
    return sessionmaker(bind=e, autoflush=autoflush)()


def _item(db, ref, vencimento, etapa=0):
    item = ItemRevisao(owner_id="user:1", tipo="erro", ref=ref,
                       disciplina="Administrativo", topico="T",
                       etapa=etapa, vencimento=AGORA)
    db.add(item)
    db.commit()
    # simula o que o Postgres devolveria (aware/NULL legado): o
    # SQLite tira o fuso e barra NULL na escrita, entao o valor
    # fica so na identidade, sem flush (autoflush=False).
    item.vencimento = vencimento
    return item


def test_registrar_acerto_aware_e_null():
    db = _db(autoflush=False)
    vencido_aware = _item(db, "9", datetime(2026, 12, 20, 12, tzinfo=UTC))
    cockpit.registrar_acerto(db, "user:1", 9, agora=AGORA)
    assert vencido_aware.etapa == 1, vencido_aware.etapa
    futuro_aware = _item(db, "10", datetime(2027, 1, 20, 12, tzinfo=UTC))
    cockpit.registrar_acerto(db, "user:1", 10, agora=AGORA)
    assert futuro_aware.etapa == 0, futuro_aware.etapa  # nao pula
    sem_data = _item(db, "11", None)
    cockpit.registrar_acerto(db, "user:1", 11, agora=AGORA)
    assert sem_data.etapa == 1, sem_data.etapa


def test_concluir_item_aware():
    db = _db(autoflush=False)
    futuro = _item(db, "9", datetime(2027, 1, 20, 12, tzinfo=UTC))
    out = cockpit.concluir_item(db, "user:1", futuro.id, agora=AGORA)
    assert out["etapa"] == 0, out  # aware futuro nao avanca
    vencido = _item(db, "10", datetime(2026, 12, 20, 12, tzinfo=UTC))
    out = cockpit.concluir_item(db, "user:1", vencido.id, agora=AGORA)
    assert out["etapa"] == 1, out
    # vencimento sai ISO ingenuo com Z, sem "+00:00Z"
    assert "+00:00" not in (out["vencimento"] or ""), out


def test_revisao_null_nao_esconde_vencida():
    e = create_engine("sqlite://")
    # schema legado: vencimento anulavel (o model atual e NOT NULL)
    with e.begin() as c:
        c.execute(text(
            "CREATE TABLE revisao_espacada (id INTEGER PRIMARY KEY, "
            "owner_id VARCHAR(120), question_id INTEGER, "
            "etapa INTEGER, vencimento DATETIME, "
            "acertos_seguidos INTEGER, erros INTEGER, "
            "concluida BOOLEAN, criado_em DATETIME, "
            "atualizado_em DATETIME)"))
    Base.metadata.create_all(e)
    db = sessionmaker(bind=e)()
    db.add(BancoUsuario(owner_id="user:1", base_ativada=True))
    comum = dict(subject="Direito Constitucional",
                 topic="Direitos fundamentais", nivel="medio",
                 needs_review=False, arquivada=False)
    pessoal = Question(owner_id="user:1",
                       statement="Qual o prazo da LAI?", **comum)
    base = Question(owner_id="local-dev",
                    statement="qual o prazo da lai", **comum)
    db.add_all([pessoal, base])
    db.flush()
    db.add_all([
        RevisaoEspacada(owner_id="user:1", question_id=pessoal.id,
                        etapa=0, vencimento=None, concluida=False),
        RevisaoEspacada(owner_id="user:1", question_id=base.id,
                        etapa=0, vencimento=AGORA - timedelta(days=1),
                        concluida=False),
    ])
    db.commit()
    dados = cockpit._dados_topicos(db, "user:1", AGORA)
    assert len(dados) == 1, dados
    t = next(iter(dados.values()))
    assert t["revisao_ativas"] == 1 and t["revisao_vencidas"] == 1, t


def test_hoje_created_at_aware():
    db = _db()
    q = Question(owner_id="user:1", subject="Administrativo",
                 topic="T", statement="Q?", correct_option="A",
                 option_a="a", needs_review=False, arquivada=False)
    db.add(q)
    db.flush()
    db.add(Attempt(owner_id="user:1", question_id=q.id,
                   is_correct=True, elapsed_seconds=120,
                   created_at=AGORA))
    db.commit()
    # como o Postgres timestamptz devolveria; se o SQLite normalizar
    # na leitura, o teste vira guarda do mesmo caminho
    db.execute(text("UPDATE attempts SET created_at = "
                    "'2026-12-28 12:00:00+00:00'"))
    db.commit()
    db.expire_all()
    out = cockpit.hoje(db, "user:1", agora=AGORA)
    assert out["indicadores"]["questoes_hoje"] == 1, out["indicadores"]
    assert out["indicadores"]["minutos_semana"] >= 2, out["indicadores"]


if __name__ == "__main__":
    test_registrar_acerto_aware_e_null()
    test_concluir_item_aware()
    test_revisao_null_nao_esconde_vencida()
    test_hoje_created_at_aware()
    print("S-387 OK")
