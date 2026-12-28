"""S-379: tabela de gabarito SEM titulo no fim do arquivo
("1-B 2-C...", colunas Q/Gab ou nuas, vertical "1 - B") vazava
grudada na alternativa E da ultima questao; nas formas em
colunas/vertical o gabarito nem era aplicado. Associacao de
colunas no enunciado (S-325) continua nao sendo gabarito."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.parsing import parse_questions

_OPTS = ("\nA) primeira alternativa\nB) segunda alternativa\n"
         "C) terceira alternativa\nD) quarta alternativa\n"
         "E) quinta alternativa\n")


def _base(n):
    return "".join(
        f"QUESTÃO {i}\nEnunciado da questao {i} sobre o tema "
        f"proposto para analise.\n{_OPTS}\n" for i in range(1, n + 1))


def _confere(r):
    assert r["found"] == 6, r
    assert [q["correct"] for q in r["questions"]] == list("BCDAEB"), r
    assert r["questions"][-1]["options"]["E"] == "quinta alternativa", r


def test_densa_sem_titulo_nao_vaza_na_e():
    _confere(parse_questions(
        _base(6) + "\n1-B 2-C 3-D 4-A 5-E 6-B\n"))


def test_colunas_q_gab_sem_titulo():
    _confere(parse_questions(
        _base(6) + "\nQuestão 1 2 3 4 5 6\nGabarito B C D A E B\n"))


def test_colunas_nuas_sem_titulo():
    _confere(parse_questions(
        _base(6) + "\n1 2 3 4 5 6\nB C D A E B\n"))


def test_vertical_sem_titulo():
    _confere(parse_questions(
        _base(6) + "\n1 - B\n2 - C\n3 - D\n4 - A\n5 - E\n6 - B\n"))


def test_associacao_no_enunciado_nao_vira_tabela():
    texto = _base(4).replace(
        "Enunciado da questao 1 sobre o tema proposto para analise.",
        "Associe as colunas a seguir para analise do candidato:\n"
        "1-A 2-B 3-C 4-D", 1)
    texto = texto.replace("E) quinta alternativa\n",
                          "E) quinta alternativa\nGabarito: B\n")
    r = parse_questions(texto)
    assert r["found"] == 4, r
    assert [q["correct"] for q in r["questions"]] == ["B"] * 4, r
