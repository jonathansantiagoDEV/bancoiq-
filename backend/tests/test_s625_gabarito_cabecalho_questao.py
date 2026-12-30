"""S-625: gabarito entre parenteses/colchetes logo apos o numero
da questao ("Questao 1 (Gabarito: B) Assinale...", material
comentado que anota a resposta na cabeca) era perdido e vazava
grudado no enunciado, embora "Gabarito: B" apos as alternativas
e na secao de comentarios ja valesse. Mencao no meio do enunciado
e gabarito duplo entre parenteses nao inventam gabarito."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test.db")

from app.services.parsing import parse_questions  # noqa: E402

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def test_gabarito_na_cabeca_da_questao():
    for cabeca in ("Questão 1 (Gabarito: B)", "Questão 1 [Gabarito: B]",
                   "1. (Gabarito: B)", "Questão 1 (Resposta: B)"):
        q = parse_questions(f"{cabeca} {_ENUN}\n{_OPTS}")["questions"][0]
        assert q["correct"] == "B", cabeca
        assert q["statement"] == _ENUN, cabeca


def test_mencao_no_meio_e_duplo_nao_inventam():
    enunciado = ("Considere o registro (Gabarito: B) citado no "
                 "material de apoio. " + _ENUN)
    q = parse_questions(f"1. {enunciado}\n{_OPTS}")["questions"][0]
    assert q["correct"] is None
    assert "(Gabarito: B)" in q["statement"]
    q = parse_questions(
        f"Questão 1 (Gabarito: B ou C) {_ENUN}\n{_OPTS}")["questions"][0]
    assert q["correct"] is None


if __name__ == "__main__":
    test_gabarito_na_cabeca_da_questao()
    test_mencao_no_meio_e_duplo_nao_inventam()
    print("S-625 OK")
