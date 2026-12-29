"""S-489: question_id sujo do lote offline derrubava a
sincronizacao: texto com milhares de digitos estourava o limite
de conversao do int() (ValueError cru, lote inteiro perdido) e
inteiro acima do bigint passava direto para a query (500 no
Postgres, classe do S-134). Id fora da faixa vale None, que a
rota ja devolve como "recusada" sem perder o resto do lote.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.services import offline  # noqa: E402

BIGINT_MAX = 9223372036854775807


def test_id_gigante_vale_none_sem_derrubar():
    assert offline._question_id("9" * 5000) is None
    assert offline._question_id(str(BIGINT_MAX + 1)) is None
    assert offline._question_id(BIGINT_MAX + 1) is None
    assert offline._question_id(10 ** 30) is None


def test_id_valido_segue_valendo():
    assert offline._question_id(2129) == 2129
    assert offline._question_id(" 2129 ") == 2129
    assert offline._question_id(BIGINT_MAX) == BIGINT_MAX


if __name__ == "__main__":
    test_id_gigante_vale_none_sem_derrubar()
    test_id_valido_segue_valendo()
    print("S-489 OK")
