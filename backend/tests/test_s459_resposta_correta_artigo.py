"""S-459: gabarito comentado com artigo na frente ("A resposta
correta e a letra B.", "A alternativa correta e a B.", "O
gabarito e a letra B.") vazava grudado na alternativa E e a
letra era perdida, embora sem o artigo ja valesse. E a mesma
cabeca inline; prosa com "a resposta a..." nao inventa."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.parsing import parse_questions

_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def _questao(tail):
    return ("1. Assinale a alternativa correta sobre o tema "
            f"apresentado no enunciado.\n{_OPTS}\n{tail}")


def test_gabarito_com_artigo_na_frente():
    for tail in ("A resposta correta é a letra B.",
                 "A alternativa correta é a B.",
                 "O gabarito é a letra B.",
                 "A resposta é B."):
        q = parse_questions(_questao(tail))["questions"][0]
        assert q["correct"] == "B", tail
        assert q["options"]["E"] == "quinta opcao", tail


def test_prosa_com_resposta_nao_inventa_gabarito():
    q = parse_questions(_questao(
        "A resposta a situações críticas exige cautela do agente."
    ))["questions"][0]
    assert q["correct"] is None
