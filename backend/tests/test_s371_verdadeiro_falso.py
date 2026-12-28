"""S-371: Verdadeiro/Falso nao era reconhecido: "Gabarito:
Verdadeiro" vazava na ultima alternativa e a questao ia sem
gabarito; "A) Verdadeiro B) Falso" na mesma linha e
"( ) Verdadeiro ( ) Falso" (inline ou em linhas) faziam a
questao sumir/fundir com a seguinte. Certo/Errado ja funcionava
nos mesmos formatos. V/F mapeia para o mesmo CERTO/ERRADO
interno (A/B), sem inventar gabarito quando nao ha."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.answer_key import extract_key
from app.services.parsing import parse_questions

_E1 = ("Julgue a afirmacao acerca da administracao publica "
       "direta e indireta dos Poderes.")
_E2 = ("Julgue outra afirmacao acerca do Poder Judiciario "
       "brasileiro e suas competencias.")


def test_gabarito_por_extenso_com_alternativas_vf():
    r = parse_questions(
        f"QUESTÃO 1\n{_E1}\nA) Verdadeiro\nB) Falso\n"
        "Gabarito: Verdadeiro\n\n"
        f"QUESTÃO 2\n{_E2}\nA) Verdadeiro\nB) Falso\n"
        "Gabarito: Falso\n")
    assert r["found"] == 2, r
    assert [q["correct"] for q in r["questions"]] == ["A", "B"], r
    assert "Gabarito" not in r["questions"][0]["options"]["B"], r


def test_vf_inline_mesma_linha():
    r = parse_questions(
        f"QUESTÃO 1\n{_E1}\nA) Verdadeiro B) Falso\nGabarito: B\n\n"
        f"QUESTÃO 2\n{_E2}\nA) Verdadeiro B) Falso\n"
        "Gabarito: Verdadeiro\n")
    assert r["found"] == 2, r
    assert [q["correct"] for q in r["questions"]] == ["B", "A"], r
    assert r["questions"][0]["options"]["A"] == "Verdadeiro", r
    assert r["questions"][0]["options"]["B"] == "Falso", r


def test_parenteses_vf_inline_e_linhas():
    r = parse_questions(
        f"QUESTÃO 1\n{_E1}\n( ) Verdadeiro ( ) Falso\n"
        "Gabarito: Verdadeiro\n\n"
        f"QUESTÃO 2\n{_E2}\n( ) Verdadeiro ( ) Falso\n"
        "Gabarito: Falso\n")
    assert r["found"] == 2, r
    assert [q["correct"] for q in r["questions"]] == ["A", "B"], r
    r = parse_questions(
        f"QUESTÃO 1\n{_E1}\n( ) Verdadeiro\n( ) Falso\n"
        "Gabarito: Verdadeiro\n\n"
        f"QUESTÃO 2\n{_E2}\n( ) Verdadeiro\n( ) Falso\n"
        "Gabarito: Falso\n")
    assert r["found"] == 2, r
    assert [q["correct"] for q in r["questions"]] == ["A", "B"], r


def test_sem_alternativas_gabarito_vf_e_sem_inventar():
    r = parse_questions(
        f"QUESTÃO 1\n{_E1}\nGabarito: Verdadeiro\n\n"
        f"QUESTÃO 2\n{_E2}\nGabarito: Falso\n\n"
        "QUESTÃO 3\nJulgue a terceira afirmacao acerca dos "
        "direitos e garantias fundamentais previstos.\n"
        "Gabarito: Verdadeiro\n")
    assert r["found"] == 3, r
    assert [q["correct"] for q in r["questions"]] == ["A", "B", "A"], r
    # sem gabarito no arquivo: nao inventa
    r = parse_questions(
        f"QUESTÃO 1\n{_E1}\nA) Verdadeiro\nB) Falso\n")
    assert r["found"] == 1 and r["questions"][0]["correct"] is None, r
    # tabela separada por extenso tambem le
    assert extract_key("1-Verdadeiro 2-Falso 3-Verdadeiro\n") == \
        {1: "CERTO", 2: "ERRADO", 3: "CERTO"}
