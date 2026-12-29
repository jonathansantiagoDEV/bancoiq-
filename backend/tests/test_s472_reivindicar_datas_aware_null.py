"""S-472: reivindicar aparelho com data aware (Postgres
timestamptz) ou NULL legado nos conflitos de revisao/nota/item
derrubava a migracao inteira com TypeError (500), para sempre:
comparar aware x naive (ou None x datetime) nao tem ordem.

Mesma classe do S-428/S-431/S-449, nos tres conflitos do
POST /auth/reivindicar que ainda comparavam o valor cru.
NULL vale o mais antigo possivel (vencimento sem data = vence
ja; nota sem data = a mais velha) e a copia gravada sai
normalizada em UTC ingenuo, nunca NULL na coluna NOT NULL.
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s472-")
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(_tmp, "t.db")
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import main  # noqa: E402
from app.models import (Base, ItemRevisao, NotaTopico,  # noqa: E402
                        RevisaoEspacada, User)
from app.schemas import ReivindicarIn  # noqa: E402

LOCAL = "aluno:abcd1234"
CONTA = "user:1"
FUSO = timezone(timedelta(hours=-3))


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    user = User(id=1, email="aluno@exemplo.com", password_hash="x")
    db.add(user)
    futuro = datetime.utcnow() + timedelta(days=7)
    # conta: revisao futura naive, nota velha, item futuro
    db.add(RevisaoEspacada(owner_id=CONTA, question_id=10, etapa=0,
                           vencimento=futuro, concluida=False))
    db.add(NotaTopico(owner_id=CONTA, disciplina="Portugues",
                      topico="Crase", texto="nota velha da conta",
                      atualizado_em=datetime(2026, 1, 1),
                      criado_em=datetime(2026, 1, 1)))
    db.add(ItemRevisao(owner_id=CONTA, tipo="grifo", ref="g1",
                       etapa=0, vencimento=futuro, concluido=False))
    # aparelho: mesmos conflitos, datas como o Postgres/legado devolve
    db.add(RevisaoEspacada(owner_id=LOCAL, question_id=10, etapa=2,
                           vencimento=futuro, concluida=False))
    db.add(NotaTopico(owner_id=LOCAL, disciplina="Portugues",
                      topico="Crase", texto="nota nova do aparelho",
                      atualizado_em=datetime(2026, 1, 1),
                      criado_em=datetime(2026, 1, 1)))
    db.add(ItemRevisao(owner_id=LOCAL, tipo="grifo", ref="g1",
                       etapa=3, vencimento=futuro, concluido=False))
    db.commit()
    # revisao do aparelho vence ontem 09:00 em UTC-3 (=12:00 UTC);
    # nota do aparelho sem atualizado_em, criada aware depois da
    # da conta; item do aparelho sem vencimento (NULL legado)
    ontem = (datetime.now(timezone.utc) - timedelta(days=1)).astimezone(FUSO)
    db.query(RevisaoEspacada).filter_by(owner_id=LOCAL).one().vencimento = ontem
    nota = db.query(NotaTopico).filter_by(owner_id=LOCAL).one()
    nota.atualizado_em = None
    nota.criado_em = datetime(2026, 6, 1, 9, 0, tzinfo=FUSO)
    db.query(ItemRevisao).filter_by(owner_id=LOCAL).one().vencimento = None
    return db, user, ontem


def test_reivindicar_conflitos_aware_e_null_nao_derruba():
    db, user, ontem = _db()
    out = main.reivindicar(ReivindicarIn(aluno="abcd1234"), user=user, db=db)
    assert out["revisoes_movidas"] == 0, out  # conflito: fica a da conta
    rev = db.query(RevisaoEspacada).filter_by(owner_id=CONTA).one()
    assert rev.etapa == 2, rev.etapa  # a que vence primeiro manda
    esperado = ontem.astimezone(timezone.utc).replace(tzinfo=None)
    assert rev.vencimento == esperado, (rev.vencimento, esperado)
    nota = db.query(NotaTopico).filter_by(owner_id=CONTA).one()
    assert nota.texto == "nota nova do aparelho", nota.texto
    assert nota.atualizado_em == datetime(2026, 6, 1, 12, 0), nota.atualizado_em
    item = db.query(ItemRevisao).filter_by(owner_id=CONTA).one()
    assert item.etapa == 3, item.etapa  # sem vencimento = vence ja
    assert item.vencimento is not None, item.vencimento
    # copias do aparelho sairam, sem duplicar
    assert db.query(RevisaoEspacada).filter_by(owner_id=LOCAL).count() == 0
    assert db.query(NotaTopico).filter_by(owner_id=LOCAL).count() == 0
    assert db.query(ItemRevisao).filter_by(owner_id=LOCAL).count() == 0


if __name__ == "__main__":
    test_reivindicar_conflitos_aware_e_null_nao_derruba()
    print("S-472 OK")
