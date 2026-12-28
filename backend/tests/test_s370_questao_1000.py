"""S-370: questao numero 1000+ sem a palavra QUESTAO ("1000.",
"1000)") nao era inicio de questao (Q_PLAIN/Q_SPACE so aceitavam
ate 3 digitos): a 1000 sumia e vazava na ultima alternativa da
999; arquivo comecando na 1000 achava 0 questoes. Com ponto de
milhar ("1.000.") virava questao numero 1 com "000." no enunciado.
"QUESTAO 1000" ja funcionava."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.parsing import parse_questions

_OPTS = ("\nA) primeira alternativa\nB) segunda alternativa\n"
         "C) terceira alternativa\nD) quarta alternativa\n"
         "E) quinta alternativa\n")


def _bloco(rotulo):
    return (f"{rotulo} Enunciado da questao sobre o tema proposto "
            f"para analise do candidato.\n{_OPTS}Gabarito: C\n\n")


def test_plain_1000_nao_some_nem_vaza():
    r = parse_questions("".join(_bloco(f"{n}.")
                                for n in (998, 999, 1000, 1001)))
    assert r["found"] == 4, r
    assert [q["number"] for q in r["questions"]] == [998, 999, 1000, 1001], r
    assert [q["correct"] for q in r["questions"]] == ["C"] * 4, r
    assert "1000" not in r["questions"][1]["options"]["E"], r


def test_plain_comecando_na_1000_e_parentese():
    r = parse_questions("".join(_bloco(f"{n}.")
                                for n in (1000, 1001, 1002)))
    assert r["found"] == 3, r
    assert [q["number"] for q in r["questions"]] == [1000, 1001, 1002], r
    r = parse_questions("".join(_bloco(f"{n})")
                                for n in (999, 1000, 1001)))
    assert [q["number"] for q in r["questions"]] == [999, 1000, 1001], r


def test_ponto_de_milhar_e_questao_kw():
    r = parse_questions("".join(_bloco(n)
                                for n in ("999.", "1.000.", "1.001.")))
    assert [q["number"] for q in r["questions"]] == [999, 1000, 1001], r
    assert r["questions"][1]["statement"].startswith("Enunciado"), r
    r = parse_questions("".join(
        f"QUESTÃO {n}\nEnunciado da questao {n} sobre o tema proposto "
        f"para analise.\n{_OPTS}Gabarito: B\n\n"
        for n in (999, 1000, 1001)))
    assert [q["number"] for q in r["questions"]] == [999, 1000, 1001], r


def test_ano_no_inicio_da_linha_nao_vira_questao():
    # guarda: numero de 4 digitos solto no texto nao desloca a cadeia
    r = parse_questions(
        "1. Enunciado da primeira questao sobre o tema proposto "
        f"para analise.\n{_OPTS}Gabarito: B\n\n"
        "2. Enunciado da segunda questao sobre o tema proposto "
        "para analise.\n2026. Foi o ano de publicacao da lei "
        f"mencionada no enunciado anterior.\n{_OPTS}Gabarito: C\n")
    assert r["found"] == 2, r
    assert [q["number"] for q in r["questions"]] == [1, 2], r
