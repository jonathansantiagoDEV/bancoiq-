"""S-496: valor_json legado com NaN/Infinity (gravado antes do
S-153 barrar na escrita) derrubava o GET /estado: json.loads aceita
as constantes, e a resposta saia com NaN/Infinity crus — JSON
invalido que o JSON.parse do navegador recusa inteiro, quebrando a
sincronia da conta para sempre.

Leitura sanea so a constante suja (vira null), sem apagar a linha
nem as chaves boas.
"""
import json
import os
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s496-")
os.environ.setdefault("DATABASE_URL", "sqlite:///" + os.path.join(_tmp, "t.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import main  # noqa: E402
from app.models import Base, EstadoConta  # noqa: E402


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    db.add_all([
        EstadoConta(owner_id="user:7", chave="bancoiq_sujo",
                    valor_json='{"x": NaN, "y": [Infinity, -Infinity, 1.5]}',
                    atualizado_em_ms=1000),
        EstadoConta(owner_id="user:7", chave="bancoiq_topo",
                    valor_json="NaN", atualizado_em_ms=1000),
        EstadoConta(owner_id="user:7", chave="bancoiq_bom",
                    valor_json='{"nota": 9.5}', atualizado_em_ms=1000),
    ])
    db.commit()
    return db


def test_estado_nan_legado_nao_derruba_leitura():
    out = main._estado_itens(SimpleNamespace(id=7), _db())
    # resposta precisa ser JSON valido de verdade (sem NaN/Infinity)
    json.dumps(out, allow_nan=False)
    sujo = out["itens"]["bancoiq_sujo"]["valor"]
    assert sujo == {"x": None, "y": [None, None, 1.5]}, sujo
    assert out["itens"]["bancoiq_topo"]["valor"] is None, out
    assert out["itens"]["bancoiq_bom"]["valor"] == {"nota": 9.5}, out


if __name__ == "__main__":
    test_estado_nan_legado_nao_derruba_leitura()
    print("S-496 OK")
