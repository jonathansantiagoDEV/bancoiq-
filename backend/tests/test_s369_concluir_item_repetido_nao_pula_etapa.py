"""S-369: concluir_item não tinha guarda de vencimento.
Repetir o POST (duplo toque/retry) avançava etapa a cada chamada —
0->1->2->3->concluído em segundos, pulando o espaçamento 1/3/7/15 sem
revisar. registrar_acerto já não avança antes de vencer; concluir segue
a mesma regra. Item já concluído também não mexe mais."""
import os, sys
from datetime import datetime, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.models import Base, ItemRevisao
from app.services import cockpit

AGORA = datetime(2026, 12, 28, 12, 0, 0)


def _db(vencimento, etapa=0, concluido=False):
    e = create_engine("sqlite://"); Base.metadata.create_all(e)
    db = sessionmaker(bind=e)()
    item = ItemRevisao(owner_id="user:1", tipo="grifo", ref="g1",
                       titulo="grifo", disciplina="Direito Constitucional",
                       topico="Direitos fundamentais", etapa=etapa,
                       vencimento=vencimento, concluido=concluido,
                       criado_em=AGORA, atualizado_em=AGORA)
    db.add(item); db.commit()
    return db, item.id


def test_repetir_concluir_antes_de_vencer_nao_avanca():
    db, item_id = _db(AGORA)  # vencido: concluir avança 0->1 (+3 dias)
    out = cockpit.concluir_item(db, "user:1", item_id, agora=AGORA)
    assert out["etapa"] == 1 and not out["concluido"], out
    # duplo toque / retry segundos depois: não avança de novo
    for _ in range(3):
        out = cockpit.concluir_item(db, "user:1", item_id,
                                    agora=AGORA + timedelta(seconds=5))
    assert out["etapa"] == 1 and not out["concluido"], out
    # vencido de novo, avança normalmente
    out = cockpit.concluir_item(db, "user:1", item_id,
                                agora=AGORA + timedelta(days=3))
    assert out["etapa"] == 2, out


def test_item_ja_concluido_nao_mexe():
    db, item_id = _db(AGORA - timedelta(days=1), etapa=1, concluido=True)
    out = cockpit.concluir_item(db, "user:1", item_id, agora=AGORA)
    assert out["etapa"] == 1 and out["concluido"], out


if __name__ == "__main__":
    test_repetir_concluir_antes_de_vencer_nao_avanca()
    test_item_ja_concluido_nao_mexe()
    print("OK")
