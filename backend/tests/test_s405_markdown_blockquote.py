"""S-405: prova colada em markdown/blockquote (negrito, #, lista,
citacao >) nao achava questao nenhuma: marcador grudava no
cabecalho e nas alternativas."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.parsing import parse_questions

def _confere(r):
    assert r["found"] == 2, r
    assert [q["correct"] for q in r["questions"]] == ["B", "C"], r
    assert r["questions"][0]["options"]["E"] == "quinta", r

def test_negrito():
    _confere(parse_questions(
        "**QUESTÃO 1**\nEnunciado um sobre o tema.\n"
        "**A)** primeira\n**B)** segunda\n**C)** terceira\n"
        "**D)** quarta\n**E)** quinta\n**Gabarito:** B\n\n"
        "**QUESTÃO 2**\nEnunciado dois sobre o tema.\n"
        "**A)** primeira\n**B)** segunda\n**C)** terceira\n"
        "**D)** quarta\n**E)** quinta\n**Gabarito:** C\n"))

def test_titulo_e_lista():
    _confere(parse_questions(
        "## Questão 1\nEnunciado um sobre o tema.\n"
        "- A) primeira\n- B) segunda\n- C) terceira\n"
        "- D) quarta\n- E) quinta\nGabarito: B\n\n"
        "## Questão 2\nEnunciado dois sobre o tema.\n"
        "- A) primeira\n- B) segunda\n- C) terceira\n"
        "- D) quarta\n- E) quinta\nGabarito: C\n"))

def test_blockquote():
    _confere(parse_questions(
        "> QUESTÃO 1\n> Enunciado um sobre o tema.\n"
        "> A) primeira\n> B) segunda\n> C) terceira\n"
        "> D) quarta\n> E) quinta\n> Gabarito: B\n\n"
        "> QUESTÃO 2\n> Enunciado dois sobre o tema.\n"
        "> A) primeira\n> B) segunda\n> C) terceira\n"
        "> D) quarta\n> E) quinta\n> Gabarito: C\n"))

if __name__ == "__main__":
    test_negrito(); test_titulo_e_lista(); test_blockquote()
    print("S-405 OK")
