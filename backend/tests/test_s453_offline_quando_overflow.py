"""S-453: respondido_em no extremo do calendario derrubava o sync.

O aparelho manda respondido_em ISO com fuso; "0001-01-01T00:00+14:00"
e "9999-12-31T23:59-14:00" passam no fromisoformat e estouram
OverflowError ao converter para UTC naive em offline._quando
(mesma classe ja tratada em sessoes_estudo S-432). Fora da janela
sa vale o relogio do servidor, como ISO invalido — nunca 500 no
lote de sincronizacao.
"""
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s453-")
os.environ.setdefault("DATABASE_URL", "sqlite:///" + _tmp + "/t.db")

from app.services import offline  # noqa: E402

AGORA = datetime(2026, 12, 29, 12, 0)


def test_quando_extremo_inicial_com_fuso_positivo():
    assert offline._quando("0001-01-01T00:00:00+14:00", AGORA) == AGORA


def test_quando_extremo_final_com_fuso_negativo():
    assert offline._quando("9999-12-31T23:59:00-14:00", AGORA) == AGORA


def test_quando_valido_segue_valendo():
    assert offline._quando("2026-12-29T09:00:00-03:00", AGORA) == \
        datetime(2026, 12, 29, 12, 0)


if __name__ == "__main__":
    test_quando_extremo_inicial_com_fuso_positivo()
    test_quando_extremo_final_com_fuso_negativo()
    test_quando_valido_segue_valendo()
    print("S-453 OK")
