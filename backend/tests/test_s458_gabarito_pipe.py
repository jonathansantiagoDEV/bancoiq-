"""S-458: gabarito inline com barra vertical ("Gabarito | B",
"Resposta | C") vazava grudado na alternativa E e a letra era
perdida, embora a tabela "1 | B" ja valesse. E o mesmo
separador da mesma cabeca inline (":"/"-"/"="/"→"). Pipe em
prosa sem cabeca de gabarito nao inventa gabarito."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.parsing import parse_questions

_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def _questao(tail):
    return ("1. Assinale a alternativa correta sobre o tema "
            f"apresentado no enunciado.\n{_OPTS}\n{tail}")


def test_gabarito_inline_pipe():
    for tail in ("Gabarito | B", "Resposta | B", "Gabarito|B"):
        q = parse_questions(_questao(tail))["questions"][0]
        assert q["correct"] == "B", tail
        assert q["options"]["E"] == "quinta opcao", tail


def test_pipe_em_prosa_nao_inventa_gabarito():
    q = parse_questions(_questao(
        "O art. 5 | inciso II trata do tema em exame."))["questions"][0]
    assert q["correct"] is None
