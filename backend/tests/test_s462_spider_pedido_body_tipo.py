"""S-462: AgentTask do Spider-gerador com body JSON que nao e objeto
(lista/texto/numero) derrubava o status do pedido com AttributeError.

O try so cobria o json.loads; pedido.get(...) em lista estoura = 500
na tela da Lei seca a cada consulta do pedido, para sempre. Mesmo
risco com quantidade gravada como texto ("5"): _validar comparava
len(questions) >= "5" e o aviso len(validas) < "5" (TypeError).
Body corrompido degrada para pedido vazio/quantidade padrao; pedido
valido segue intacto.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s462-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import main  # noqa: E402
from app.agents import AgentResponse, AgentTask  # noqa: E402
from app.models import Base  # noqa: E402


def _db(body, status="pending"):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    tarefa = AgentTask(sender="site-spider-gerador",
                       idempotency_key="s462", type="question",
                       status=status, title="pedido", body=body)
    db.add(tarefa)
    db.commit()
    return db, tarefa


def test_body_lista_e_texto_degradam_para_vazio():
    for body in ('["legado"]', '"legado"', "42", "null"):
        db, tarefa = _db(body)
        out = main._spider_pedido_out(db, tarefa)
        assert out["estado"] == "enviado", (body, out)
        assert out["questions"] == [], (body, out)


def test_quantidade_texto_com_entrega_nao_derruba():
    db, tarefa = _db('{"user_id": 999, "quantidade": "5", "lei": "cf88"}',
                     status="done")
    db.add(AgentResponse(task_id=tarefa.id, author="spider",
                         kind="entrega", body='{"questions": []}'))
    db.commit()
    out = main._spider_pedido_out(db, tarefa)
    assert out["estado"] == "erro", out  # nenhuma valida, sem 500
    assert out["quantidade"] == 5, out


if __name__ == "__main__":
    test_body_lista_e_texto_degradam_para_vazio()
    test_quantidade_texto_com_entrega_nao_derruba()
    print("S-462 OK")
