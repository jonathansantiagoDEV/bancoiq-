"""S-384 (residual, NAO REPRODUZIDO): _pedidos_spider usa LIKE
como pre-filtro (S-260) e o padrao tem "_" (curinga de 1 caractere
em "user_id") e "%" nas pontas — risco levantado de exportar/
apagar pedido de OUTRA conta casando pelo padrao.

Nao reproduz: o LIKE e so candidato; a conferencia exata do JSON
(dono == user_id, bool fora, texto so digitos) decide. Este teste
guarda o comportamento: trecho citando o padrao, chave "userXid"
(casa o "_" do LIKE), user_id texto com "%" e id com o da conta
como prefixo nao entram; pedido legitimo (int e texto) entra.
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.agents import AgentTask  # noqa: E402
from app.lgpd import _pedidos_spider  # noqa: E402
from app.models import Base  # noqa: E402

ANA, BIA = 12, 34


def _db():
    e = create_engine("sqlite://")
    Base.metadata.create_all(e)
    db = sessionmaker(bind=e)()

    def pedido(chave, corpo):
        return AgentTask(sender="site-spider-gerador",
                         idempotency_key=chave, type="question",
                         title="Gerar", status="done",
                         body=json.dumps(corpo, ensure_ascii=False))

    db.add_all([
        pedido("ana-int", {"user_id": ANA, "trecho": "da Ana"}),
        pedido("ana-txt", {"user_id": str(ANA), "trecho": "da Ana txt"}),
        # trecho da Bia cita o padrao da Ana com curingas
        pedido("bia", {"user_id": BIA,
                       "trecho": f'cita "user_id": {ANA}, e %_ no texto'}),
        # "userXid" casa o "_" do LIKE; dono exato e a Bia
        pedido("bia-x", {"userXid": ANA, "user_id": BIA,
                         "trecho": "da Bia x"}),
        # user_id texto com curinga nao e digito: fora
        pedido("curinga", {"user_id": f"{ANA}%", "trecho": "ninguem"}),
        # id que comeca com o da Ana nao e o da Ana
        pedido("prefixo", {"user_id": ANA * 10, "trecho": "outra"}),
        pedido("bool", {"user_id": True, "trecho": "ninguem"}),
    ])
    db.commit()
    return db


def test_like_nao_atravessa_conta():
    db = _db()
    ana = [t.idempotency_key for t in _pedidos_spider(db, ANA)]
    assert ana == ["ana-int", "ana-txt"], ana
    bia = [t.idempotency_key for t in _pedidos_spider(db, BIA)]
    assert bia == ["bia", "bia-x"], bia


if __name__ == "__main__":
    test_like_nao_atravessa_conta()
    print("S-384 OK (nao reproduzido; guarda)")
