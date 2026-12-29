"""S-457: "Questao n. 1" / "Questao num. 1" / "Questao numero 1"
nao eram inicio de questao (so "Questao n.o 1" valia): as
questoes fundiam numa so, com as alternativas deslocadas e a
ultima engolida. E a mesma cabeca com a abreviatura de numero
por extenso/sem o ordinal."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.parsing import parse_questions

_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def _prova(cabeca):
    return "\n\n".join(
        f"{cabeca.format(n=n)} Assinale a alternativa correta "
        f"sobre o tema apresentado no enunciado.\n{_OPTS}"
        for n in (1, 2, 3))


def test_questao_n_ponto_num_e_numero():
    for cabeca in ("Questão n. {n}.", "Questão num. {n}.",
                   "Questão número {n}.", "Questão N. {n}."):
        r = parse_questions(_prova(cabeca))
        assert r["found"] == 3, cabeca
        assert [q["number"] for q in r["questions"]] == [1, 2, 3]
        for q in r["questions"]:
            assert q["options"]["E"] == "quinta opcao", cabeca
            assert "Questão" not in q["statement"], cabeca
