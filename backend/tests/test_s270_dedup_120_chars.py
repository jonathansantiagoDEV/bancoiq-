"""S-270: dedup pelos primeiros 120 caracteres apagava questao distinta.

questoes_geradas._validar e o seen de ja_tem usavam a chave
enunciado[:120]; ai_extract usava (numero, enunciado[:120]). Duas
questoes com tronco comum longo que diferem depois do caractere
120 (negacao, prazo, objeto) caiam como duplicada. A chave passa a
ser o enunciado inteiro normalizado; duplicada de verdade segue fora.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services import questoes_geradas as qg  # noqa: E402

TRONCO = ("Considere a situacao hipotetica em que o servidor publico "
          "municipal, no exercicio regular das suas atribuicoes "
          "funcionais previstas na legislacao de regencia aplicavel "
          "ao caso concreto descrito no enunciado desta questao, ")
OPTS = {"A": "alfa um", "B": "beta dois", "C": "gama tres",
        "D": "delta quatro", "E": "epsilon cinco"}


def _q(statement):
    return {"statement": statement, "options": dict(OPTS),
            "answer": "A", "explanation": "porque o texto diz assim",
            "artigo": "Art. 5"}


def test_tronco_comum_longo_nao_e_duplicada():
    assert len(TRONCO) > 120
    questions, seen = [], set()
    qg._validar([_q(TRONCO + "pode ser removido de oficio."),
                 _q(TRONCO + "nao pode ser removido de oficio.")],
                questions, seen, 10)
    assert len(questions) == 2, questions


def test_duplicada_de_verdade_segue_fora():
    questions, seen = [], set()
    qg._validar([_q(TRONCO + "pode ser removido de oficio."),
                 _q(TRONCO + "pode ser removido de oficio.")],
                questions, seen, 10)
    assert len(questions) == 1, questions
