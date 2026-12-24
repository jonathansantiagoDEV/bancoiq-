"""S-134: faixa do question_id no schema de tentativa.

AttemptIn.question_id ia direto para a query (Question.id == ...);
inteiro acima do bigint do Postgres estoura na comparacao e vira
500 em vez da recusa amigavel "questao nao esta mais no acervo"
(mesma classe ja protegida em _quando_sync para atualizadoEm).
Faixa generosa: id real e positivo e cabe folgado no bigint.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pydantic import ValidationError

from app.schemas import AttemptIn, SincronizarIn

BIGINT_MAX = 9223372036854775807


def _recusado(fn):
    try:
        fn()
    except ValidationError:
        return True
    return False


def test_fora_da_faixa_recusado():
    assert _recusado(lambda: AttemptIn(question_id=BIGINT_MAX + 1))
    assert _recusado(lambda: AttemptIn(question_id=10 ** 30))
    assert _recusado(lambda: AttemptIn(question_id=0))
    assert _recusado(lambda: AttemptIn(question_id=-1))
    assert _recusado(lambda: SincronizarIn(
        respostas=[{"question_id": BIGINT_MAX + 1}]))


def test_legitimo_passa():
    assert AttemptIn(question_id=1).question_id == 1
    assert AttemptIn(question_id=2129, selected_option="A",
                     elapsed_seconds=42).elapsed_seconds == 42
    lote = SincronizarIn(respostas=[{"question_id": 7},
                                    {"question_id": 8}])
    assert len(lote.respostas) == 2
