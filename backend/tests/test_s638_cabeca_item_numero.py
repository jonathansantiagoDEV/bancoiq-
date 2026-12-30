"""S-638: cabeca "Item 1."/"Item 1 -" (prova de itens, estilo
Cebraspe) nao era reconhecida -- as questoes fundiam numa so e o
gabarito se perdia, embora "Questao 1"/"Pergunta 1" (S-589) ja
valessem e "item" ja fosse nome da questao na tabela em colunas
(S-578) e no gabarito "item B" (S-613). "Item correto: C" segue
sendo gabarito, nao cabeca."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.parsing import parse_questions  # noqa: E402

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def _prova(cabeca):
    return "\n\n".join(
        f"{cabeca.format(n=n)} {_ENUN}\n{_OPTS}\nGabarito: B"
        for n in (1, 2, 3))


def test_cabeca_item_numero():
    for cabeca in ("Item {n}.", "Item {n} -", "item {n}:",
                   "ITEM {n})"):
        r = parse_questions(_prova(cabeca))
        assert r["found"] == 3, (cabeca, r)
        assert [q["number"] for q in r["questions"]] == [1, 2, 3], cabeca
        assert [q["correct"] for q in r["questions"]] == ["B"] * 3, cabeca
        assert r["questions"][0]["statement"] == _ENUN, cabeca


def test_item_correto_continua_gabarito():
    r = parse_questions(f"Questão 1. {_ENUN}\n{_OPTS}\nItem correto: C")
    assert r["found"] == 1, r
    assert r["questions"][0]["correct"] == "C", r


if __name__ == "__main__":
    test_cabeca_item_numero()
    test_item_correto_continua_gabarito()
    print("S-638 OK")
