"""S-594: composicao do simulado com NaN/Infinity legado dentro
do objeto (gravada antes do S-153 barrar na escrita, classe
S-508) passava no json.loads do S-452 e saia crua no
resumo/detalhe/historico: JSON invalido que o navegador nao
abre, e a prova entregue sumia da tela. 1e999 idem (Infinity
pelo parse_float, nao pelo parse_constant).

Nao-finito vale None so naquele valor; o resto da composicao e
da prova segue intacto, sem apagar o simulado.
"""
import json
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s594-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, Simulado  # noqa: E402
from app.services import simulado  # noqa: E402

AGORA = datetime(2026, 12, 30, 12, 0)


def _db(composicao):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    s = Simulado(owner_id="user:594", status="entregue",
                 iniciado_em=AGORA, prazo_em=AGORA, entregue_em=AGORA,
                 duracao_segundos=10800, composicao=composicao)
    db.add(s)
    db.commit()
    db.expire_all()
    return db, db.get(Simulado, s.id)


def test_composicao_nan_infinity_vale_none_so_no_valor():
    db, s = _db('{"total": NaN, "esperado": 60,'
                ' "blocos": {"gerais": {"montadas": Infinity,'
                ' "peso": 1}}, "taxa": 1e999, "minimo": -Infinity}')
    resumo = simulado.resumo(db, s, AGORA)
    json.dumps(resumo, allow_nan=False)
    comp = resumo["composicao"]
    assert comp["total"] is None and comp["esperado"] == 60, comp
    assert comp["blocos"]["gerais"]["montadas"] is None, comp
    assert comp["blocos"]["gerais"]["peso"] == 1, comp
    assert comp["taxa"] is None and comp["minimo"] is None, comp
    detalhe = simulado.detalhe(db, s, AGORA)
    json.dumps(detalhe, allow_nan=False)
    assert detalhe["resultado"]["composicao"] == comp, detalhe


def test_composicao_valida_segue_intacta():
    db, s = _db('{"total": 60, "taxa": 0.5}')
    assert simulado.resumo(db, s, AGORA)["composicao"] == {
        "total": 60, "taxa": 0.5}


if __name__ == "__main__":
    test_composicao_nan_infinity_vale_none_so_no_valor()
    test_composicao_valida_segue_intacta()
    print("S-594 OK")
