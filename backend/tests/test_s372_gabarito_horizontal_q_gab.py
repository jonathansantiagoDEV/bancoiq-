"""S-372: tabela de gabarito horizontal em linhas Q/Gab
("Questao 1 2 3..." / "Gabarito B C D...", inclusive com pipes
"Q | 1 | 2" / "Gab | B | C") dentro do arquivo de questoes
nao era aplicada: as questoes iam sem gabarito (o arquivo
separado ja lia a forma sem pipes). Linha longa de colunas
(30 questoes) tambem cortava a regiao do titulo GABARITO.
Horizontal "1-A 2-B 3-C" ja funcionava."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.answer_key import extract_key
from app.services.parsing import parse_questions

_OPTS = ("\nA) primeira alternativa\nB) segunda alternativa\n"
         "C) terceira alternativa\nD) quarta alternativa\n"
         "E) quinta alternativa\n")


def _base(n):
    return "".join(
        f"QUESTÃO {i}\nEnunciado da questao {i} sobre o tema "
        f"proposto para analise.\n{_OPTS}\n" for i in range(1, n + 1))


def test_linhas_q_gab_com_titulo():
    r = parse_questions(_base(6) + "\nGABARITO\n"
                        "Questão 1 2 3 4 5 6\nGabarito B C D A E B\n")
    assert r["found"] == 6, r
    assert [q["correct"] for q in r["questions"]] == list("BCDAEB"), r


def test_linhas_q_gab_com_pipes():
    r = parse_questions(_base(6) + "\nGABARITO\n"
                        "Q | 1 | 2 | 3 | 4 | 5 | 6\n"
                        "Gab | B | C | D | A | E | B\n")
    assert [q["correct"] for q in r["questions"]] == list("BCDAEB"), r
    assert extract_key("Q | 1 | 2 | 3 | 4 | 5 | 6\n"
                       "Gab | B | C | D | A | E | B\n") == \
        {1: "B", 2: "C", 3: "D", 4: "A", 5: "E", 6: "B"}


def test_q_gab_linha_longa_e_horizontal_regressao():
    letras = ["ABCDE"[i % 5] for i in range(1, 31)]
    r = parse_questions(
        _base(30) + "\nGABARITO\nQuestão "
        + " ".join(map(str, range(1, 31)))
        + "\nGabarito " + " ".join(letras) + "\n")
    assert r["found"] == 30, r
    assert [q["correct"] for q in r["questions"]] == letras, r
    # horizontal classica segue valendo
    r = parse_questions(_base(6) + "\nGABARITO\n"
                        "1-B 2-C 3-D 4-A 5-E 6-B\n")
    assert [q["correct"] for q in r["questions"]] == list("BCDAEB"), r
