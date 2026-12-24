# S-129: CronogramaIn.datas sem teto — lista gigante (ate o teto de corpo)
# era varrida/ordenada a cada PUT /cronograma. Uso real: dezenas de datas.
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from pydantic import ValidationError
from app.schemas import CronogramaIn

def test_legitimo_passa():
    d = CronogramaIn(datas=["2026-12-14", "2026-12-15"])
    assert len(d.datas) == 2

def test_lista_gigante_recusada():
    try:
        CronogramaIn(datas=["2026-12-14"] * 5000)
        assert False, "lista gigante aceita"
    except ValidationError:
        pass

def test_item_gigante_recusado():
    try:
        CronogramaIn(datas=["x" * 5000])
        assert False, "item gigante aceito"
    except ValidationError:
        pass
