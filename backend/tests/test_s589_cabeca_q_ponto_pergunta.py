"""S-589: cabeca de questao "Q. 1" (ponto e espaco) e
"Pergunta 1:" nao era reconhecida -- a prova voltava sem as
questoes numeradas (so o fallback sem letras achava uma, sem
gabarito), embora "Q.1"/"Q1"/"Questao 1" ja valessem e
"pergunta" ja fosse sinonimo de enunciado no CSV (S-352).
Sao as cabecas de simulado/material exportado. A matriz de
gabarito "Q. 1: B" continua sendo gabarito, nao questao."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test_s589.db")

from app.services.answer_key import extract_key  # noqa: E402
from app.services.parsing import parse_questions  # noqa: E402

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def _prova(cabeca):
    return "\n\n".join(
        f"{cabeca.format(n=n)} {_ENUN}\n{_OPTS}\nGabarito: B"
        for n in (1, 2, 3))


def test_cabeca_q_ponto_espaco_e_pergunta():
    for cabeca in ("Q. {n}", "Pergunta {n}:", "Pergunta {n} -",
                   "pergunta {n}."):
        r = parse_questions(_prova(cabeca))
        assert r["found"] == 3, (cabeca, r)
        assert [q["number"] for q in r["questions"]] == [1, 2, 3], cabeca
        assert [q["correct"] for q in r["questions"]] == ["B"] * 3, cabeca
        assert r["questions"][0]["statement"] == _ENUN, cabeca


def test_matriz_q_ponto_continua_gabarito():
    assert extract_key("Q. 1: B\nQ. 2: C\nQ. 3: D") == \
        {1: "B", 2: "C", 3: "D"}


if __name__ == "__main__":
    test_cabeca_q_ponto_espaco_e_pergunta()
    test_matriz_q_ponto_continua_gabarito()
    print("S-589 OK")
