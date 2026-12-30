"""S-680: concluido legado em texto no card de revisao
(ItemRevisao, cockpit): "false" lia True no ORM, entao acerto
vencido nunca avancava o card e concluir_item devolvia sem
avancar, mostrando concluido=True; "true" em texto nao casava
o isnot(True) do Hoje/detalhe e card concluido voltava para a
fila de grifos. S-595 saneou a fila espacada; o card ficou.

Leitura pelo CAST p/ texto: so afirmativo explicito conclui;
"false"/lixo segue ativo e avanca, sem apagar o card.
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s679-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, ItemRevisao  # noqa: E402
from app.services import cockpit  # noqa: E402

AGORA = datetime(2026, 12, 30, 12, 0)
DONO = "user:679"


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    ids = {}
    for ref, etapa in (("101", 0), ("102", 1), ("g679", 0)):
        item = ItemRevisao(owner_id=DONO,
                           tipo="grifo" if ref == "g679" else "erro",
                           ref=ref, titulo="Card " + ref,
                           disciplina="Direito Constitucional",
                           topico="Art. 5", etapa=etapa,
                           vencimento=AGORA - timedelta(days=1),
                           concluido=False, criado_em=AGORA)
        db.add(item)
        db.commit()
        ids[ref] = item.id
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE itens_revisao SET concluido='false'"
            " WHERE ref IN ('101','102')"))
        conn.execute(text(
            "UPDATE itens_revisao SET concluido='true'"
            " WHERE ref='g679'"))
    db.expire_all()
    return db, ids


def test_acerto_e_concluir_avancam_card_false_texto():
    db, ids = _db()
    cockpit.registrar_acerto(db, DONO, 101, agora=AGORA)
    db.commit()
    card = db.get(ItemRevisao, ids["101"])
    assert card.etapa == 1, card.etapa
    out = cockpit.concluir_item(db, DONO, ids["102"], agora=AGORA)
    assert out["etapa"] == 2, out
    assert out["concluido"] is False, out


def test_grifo_concluido_true_texto_fora_do_hoje():
    db, ids = _db()
    hoje = cockpit.hoje(db, DONO, agora=AGORA)
    grifos = [i for i in hoje["itens"] if i["tipo"] == "grifos"]
    assert grifos == [], hoje["itens"]


if __name__ == "__main__":
    test_acerto_e_concluir_avancam_card_false_texto()
    test_grifo_concluido_true_texto_fora_do_hoje()
    print("S-680 OK")
