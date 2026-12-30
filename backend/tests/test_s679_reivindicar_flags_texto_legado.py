"""S-679: flags legadas em texto no reivindicar (concluida/
concluido/base_ativada "false"/"true" de coluna antiga) lidas
pelo ORM como True sempre: revisao/card ativos do aparelho nao
venciam a copia concluida da conta (progresso ativo perdido na
migracao) e base_ativada="false" do aparelho ativava o acervo
compartilhado na conta que nunca ativou. S-653 saneou a leitura
da base no servico; o reivindicar ficou no bool cru.

Leitura pelo CAST p/ texto: so afirmativo explicito conclui/
ativa; negativa segue ativa/desativada, sem apagar linha.
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s678-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import main  # noqa: E402
from app.models import (BancoUsuario, Base, ItemRevisao,  # noqa: E402
                        RevisaoEspacada, User)
from app.schemas import ReivindicarIn  # noqa: E402

LOCAL = "aluno:abcd6789"
CONTA = "user:678"


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    user = User(id=678, email="aluno678@exemplo.com", password_hash="x")
    db.add(user)
    futuro = datetime.utcnow() + timedelta(days=7)
    # conta: revisao e card concluidos; aparelho: ativos vencendo antes
    db.add(RevisaoEspacada(owner_id=CONTA, question_id=10, etapa=3,
                           vencimento=futuro, concluida=True))
    db.add(ItemRevisao(owner_id=CONTA, tipo="grifo", ref="g678",
                       etapa=3, vencimento=futuro, concluido=True))
    db.add(RevisaoEspacada(owner_id=LOCAL, question_id=10, etapa=1,
                           vencimento=futuro - timedelta(days=3),
                           concluida=False))
    db.add(ItemRevisao(owner_id=LOCAL, tipo="grifo", ref="g678",
                       etapa=1, vencimento=futuro - timedelta(days=3),
                       concluido=False))
    db.add(BancoUsuario(owner_id=LOCAL, base_ativada=False))
    db.commit()
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE revisao_espacada SET concluida='true'"
            " WHERE owner_id=:o"), {"o": CONTA})
        conn.execute(text(
            "UPDATE revisao_espacada SET concluida='false'"
            " WHERE owner_id=:o"), {"o": LOCAL})
        conn.execute(text(
            "UPDATE itens_revisao SET concluido='true'"
            " WHERE owner_id=:o"), {"o": CONTA})
        conn.execute(text(
            "UPDATE itens_revisao SET concluido='false'"
            " WHERE owner_id=:o"), {"o": LOCAL})
        conn.execute(text(
            "UPDATE banco_usuario SET base_ativada='false'"
            " WHERE owner_id=:o"), {"o": LOCAL})
    db.expire_all()
    return db, user


def test_ativo_do_aparelho_vence_concluido_e_base_nao_ativa():
    db, user = _db()
    main.reivindicar(ReivindicarIn(aluno="abcd6789"), user=user, db=db)
    rev = db.query(RevisaoEspacada).filter_by(owner_id=CONTA).one()
    assert rev.etapa == 1, rev.etapa
    assert not rev.concluida, rev.concluida
    item = db.query(ItemRevisao).filter_by(owner_id=CONTA).one()
    assert item.etapa == 1, item.etapa
    assert not item.concluido, item.concluido
    # base nunca ativada no aparelho nao ativa na conta
    assert main.banco_svc.base_ativada(db, CONTA) is False
    assert db.query(RevisaoEspacada).filter_by(owner_id=LOCAL).count() == 0
    assert db.query(ItemRevisao).filter_by(owner_id=LOCAL).count() == 0


if __name__ == "__main__":
    test_ativo_do_aparelho_vence_concluido_e_base_nao_ativa()
    print("S-679 OK")
