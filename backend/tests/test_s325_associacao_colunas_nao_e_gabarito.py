"""S-325 GRAVE: linha de associacao de colunas no enunciado
("1-A 2-B 3-C 4-D") virava tabela de gabarito solta e sobrescrevia
o Gabarito inline explicito de cada questao. Correcao: tabela solta
so depois do inicio da ultima questao e inline acima da tabela.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.parsing import parse_questions


def _questao(n, extra=""):
    return (f"QUESTAO {n}. Enunciado da questao {n} sobre o tema "
            f"proposto para analise do candidato. {extra}\n"
            "A) primeira alternativa\nB) segunda alternativa\n"
            "C) terceira alternativa\nD) quarta alternativa\n"
            "E) quinta alternativa\nGabarito: B\n")


def test_associacao_no_enunciado_nao_sobrescreve_inline():
    texto = (_questao(1, "Associe as colunas:\n1-A 2-B 3-C 4-D")
             + _questao(2) + _questao(3) + _questao(4))
    r = parse_questions(texto)
    assert r["found"] == 4, r
    assert [q["correct"] for q in r["questions"]] == ["B"] * 4, r


def test_tabela_solta_no_fim_segue_valendo():
    texto = "".join(
        _questao(n).replace("Gabarito: B\n", "") for n in (1, 2, 3, 4))
    texto += "1-A 2-B 3-C 4-D\n"
    r = parse_questions(texto)
    assert [q["correct"] for q in r["questions"]] == ["A", "B", "C", "D"], r
