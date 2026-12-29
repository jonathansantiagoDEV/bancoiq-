"""S-468: alternativas com fecha-chave ("A} texto") nao eram
reconhecidas -- a prova inteira voltava found=0, embora "A]"
(S-456) e "[A]"/"(A)" ja valessem. E o mesmo marcador de
alternativa com o fechamento trocado, comum em material
copiado/convertido."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.parsing import parse_questions

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."


def test_alternativas_fecha_chave():
    texto = (f"1. {_ENUN}\n"
             "A} primeira opcao\nB} segunda opcao\nC} terceira opcao\n"
             "D} quarta opcao\nE} quinta opcao\nGabarito: B")
    q = parse_questions(texto)["questions"][0]
    assert q["options"] == {
        "A": "primeira opcao", "B": "segunda opcao",
        "C": "terceira opcao", "D": "quarta opcao",
        "E": "quinta opcao"}
    assert q["correct"] == "B"


def test_alternativas_fecha_chave_mesma_linha():
    texto = (f"1. {_ENUN}\n"
             "A} primeira opcao B} segunda opcao C} terceira opcao "
             "D} quarta opcao E} quinta opcao")
    q = parse_questions(texto)["questions"][0]
    assert q["options"]["A"] == "primeira opcao"
    assert q["options"]["C"] == "terceira opcao"
    assert q["options"]["E"] == "quinta opcao"
    assert q["correct"] is None  # sem gabarito no arquivo, nao inventa
