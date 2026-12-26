import json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")
from app.schemas import CronometroIn, EstadoIn, _MS_MAX

def test_nao_finito_corta_sem_recusar_lote():
    payload = json.loads('{"itens":{"k":{"valor":1,"atualizadoEm":1e999},'
                         '"bom":{"valor":2,"atualizadoEm":1700000000000}}}')
    estado = EstadoIn(**payload)
    assert estado.itens["k"].atualizadoEm == _MS_MAX, estado.itens
    assert estado.itens["bom"].atualizadoEm == 1700000000000
    assert CronometroIn(atualizadoEm=float("nan")).atualizadoEm == 0
    assert CronometroIn(atualizadoEm=float("-inf")).atualizadoEm == -_MS_MAX
