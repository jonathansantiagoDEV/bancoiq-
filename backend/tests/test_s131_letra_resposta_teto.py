"""S-131: tetos de entrada em GabaritoIn/SimuladoRespostaIn/AceitarTermosIn.

Os handlers so aceitam uma letra A-E (strip+upper+in ABCDE) e a
versao dos termos e ignorada no aceite (grava a do servidor), mas
sem teto no schema texto gigante era parseado/normalizado inteiro
a cada pedido. Tetos generosos: letra/resposta 8, versao 32.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pydantic import ValidationError

from app.schemas import AceitarTermosIn, GabaritoIn, SimuladoRespostaIn


def _recusado(fn):
    try:
        fn()
    except ValidationError:
        return True
    return False


def test_gigantes_recusados():
    assert _recusado(lambda: GabaritoIn(letra="x" * 9))
    assert _recusado(lambda: SimuladoRespostaIn(resposta="x" * 9))
    assert _recusado(lambda: AceitarTermosIn(versao="x" * 33))


def test_legitimo_passa():
    assert GabaritoIn(letra="C").letra == "C"
    assert SimuladoRespostaIn(resposta="e").resposta == "e"
    assert SimuladoRespostaIn(resposta=None).resposta is None
    assert AceitarTermosIn(versao="2026-12-21").versao == "2026-12-21"
    assert AceitarTermosIn().versao is None
