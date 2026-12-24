"""S-130: tetos de entrada em SincronizarIn/AttemptIn.

Sem teto no schema, lista gigante (ate o corpo de 2 MB) era
parseada inteira antes do 413 do servico (MAX_RESPOSTAS_LOTE=500),
e client_id/respondido_em gigantes eram ecoados/ordenados.
Tetos generosos: respostas 5000 (10x o lote legitimo, o 413
amigavel segue valendo de 501 a 5000), client_id 64 (regex do
servico), respondido_em 40 (ISO), selected_option 8.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pydantic import ValidationError

from app.schemas import AttemptIn, SincronizarIn


def _recusado(fn):
    try:
        fn()
    except ValidationError:
        return True
    return False


def test_lista_gigante_recusada():
    item = {"question_id": 1}
    assert _recusado(lambda: SincronizarIn(respostas=[item] * 5001))


def test_campos_gigantes_recusados():
    assert _recusado(lambda: AttemptIn(question_id=1, client_id="x" * 65))
    assert _recusado(
        lambda: AttemptIn(question_id=1, respondido_em="x" * 41))
    assert _recusado(
        lambda: AttemptIn(question_id=1, selected_option="x" * 9))


def test_legitimo_passa():
    lote = SincronizarIn(respostas=[{
        "question_id": 1, "selected_option": "A", "elapsed_seconds": 30,
        "client_id": "a" * 64, "respondido_em": "2026-12-23T22:00:00-03:00",
    }] * 500)
    assert len(lote.respostas) == 500
    assert AttemptIn(question_id=2).selected_option is None
