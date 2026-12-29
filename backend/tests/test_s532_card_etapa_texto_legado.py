"""S-532: card de revisao (ItemRevisao) legado com etapa fora de
tipo (texto "abc", fracionaria 2.5, NaN float de coluna antiga sem
tipo forte) derrubava Hoje/detalhe do topico e o avanco do card:
_item_out fazia min(etapa, 3) cru (TypeError com texto, indice
float na lista) e registrar_acerto/concluir_item faziam
max(0, etapa) cru. S-320 cobriu etapa negativa, S-520 a fila
(RevisaoEspacada) NULL — o card ficou.

Texto numerico vale como numero (padrao S-509/S-520); lixo/NaN
vale 0 (primeiro intervalo), clampada em 0..3, sem apagar o card.
Card bom segue igual.
"""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s532-")
os.environ.setdefault("DATABASE_URL", "sqlite:///" + _tmp + "/t.db")
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, ItemRevisao  # noqa: E402
from app.services import cockpit  # noqa: E402

AGORA = datetime(2026, 12, 29, 12, 0)


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    ids = {}
    for nome, etapa in (("suja", 0), ("fracionaria", 0),
                        ("erro", 0), ("boa", 2)):
        item = ItemRevisao(owner_id="user:532", tipo="erro",
                           ref=nome, titulo=nome, etapa=etapa,
                           vencimento=AGORA - timedelta(days=1),
                           concluido=False)
        db.add(item)
        db.commit()
        ids[nome] = item.id
    with engine.begin() as conn:
        conn.execute(text("UPDATE itens_revisao SET etapa = 'abc'"
                          " WHERE id IN (:a, :b)"),
                     {"a": ids["suja"], "b": ids["erro"]})
        conn.execute(text("UPDATE itens_revisao SET etapa = 2.5"
                          " WHERE id = :a"), {"a": ids["fracionaria"]})
    db.expire_all()
    return db, ids


def test_card_etapa_suja_degrada_so_ela():
    db, ids = _db()
    suja = db.get(ItemRevisao, ids["suja"])
    out = cockpit._item_out(suja)
    assert out["etapa"] == 0 and out["intervalo_dias"] == 1, out
    boa = db.get(ItemRevisao, ids["boa"])
    out = cockpit._item_out(boa)
    assert out["etapa"] == 2 and out["intervalo_dias"] == 7, out
    # NaN em memoria nao sai no JSON (invalido p/ o navegador)
    nan = ItemRevisao(id=99, tipo="grifo", ref="x",
                      etapa=float("nan"), vencimento=AGORA)
    out = cockpit._item_out(nan)
    json.dumps(out, allow_nan=False)
    assert out["etapa"] == 0 and out["intervalo_dias"] == 1, out


def test_avanco_card_etapa_suja_nao_derruba():
    db, ids = _db()
    # concluir vencida com etapa lixo: base 0, avanca p/ 1 (3 dias)
    out = cockpit.concluir_item(db, "user:532", ids["suja"], AGORA)
    assert out["etapa"] == 1 and out["intervalo_dias"] == 3, out
    assert out["concluido"] is False, out
    # etapa fracionaria 2.5 vale 2: concluir avanca p/ 3 (15 dias)
    out = cockpit.concluir_item(db, "user:532", ids["fracionaria"],
                                AGORA)
    assert out["etapa"] == 3 and out["intervalo_dias"] == 15, out
    # acerto vencido em card de erro com etapa lixo: idem base 0
    cockpit.registrar_acerto(db, "user:532", 0, AGORA)  # sem card: ok
    item = db.get(ItemRevisao, ids["erro"])
    item.ref = "7"
    db.commit()
    cockpit.registrar_acerto(db, "user:532", 7, AGORA)
    assert item.etapa == 1, item.etapa
    assert item.vencimento == AGORA + timedelta(days=3), item.vencimento


if __name__ == "__main__":
    test_card_etapa_suja_degrada_so_ela()
    test_avanco_card_etapa_suja_nao_derruba()
    print("S-532 OK")
