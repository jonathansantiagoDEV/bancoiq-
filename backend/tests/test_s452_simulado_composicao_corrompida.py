"""S-452: composicao gravada corrompida derrubava o simulado.

resumo()/_resultado() faziam json.loads(simulado.composicao)
sem guarda: texto legado/fora do formato ("nao-json{") estourava
JSONDecodeError = 500 no historico e no detalhe, para sempre,
mesmo com a prova entregue e as tentativas intactas. JSON que
nao e objeto (lista) saia como lista onde a tela espera objeto.
Composicao e so o retrato da montagem: corrompida vale {}.
"""
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s452-")
os.environ.setdefault("DATABASE_URL", "sqlite:///" + _tmp + "/t.db")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, Simulado  # noqa: E402
from app.services import simulado  # noqa: E402

AGORA = datetime(2026, 12, 29, 12, 0)


def _db(composicao):
    e = create_engine("sqlite://")
    Base.metadata.create_all(e)
    db = sessionmaker(bind=e)()
    s = Simulado(owner_id="user:1", status="entregue",
                 iniciado_em=AGORA, prazo_em=AGORA, entregue_em=AGORA,
                 duracao_segundos=10800, composicao=composicao)
    db.add(s)
    db.commit()
    return db, s


def test_resumo_composicao_nao_json_vale_vazio():
    db, s = _db("nao-json{")
    r = simulado.resumo(db, s, AGORA)
    assert r["composicao"] == {}, r


def test_detalhe_composicao_lista_vale_vazio():
    db, s = _db('["legado"]')
    d = simulado.detalhe(db, s, AGORA)
    assert d["composicao"] == {}, d
    assert d["resultado"]["composicao"] == {}, d["resultado"]


def test_composicao_valida_segue_intacta():
    db, s = _db('{"total": 60}')
    assert simulado.resumo(db, s, AGORA)["composicao"] == {"total": 60}


if __name__ == "__main__":
    test_resumo_composicao_nao_json_vale_vazio()
    test_detalhe_composicao_lista_vale_vazio()
    test_composicao_valida_segue_intacta()
    print("S-452 OK")
