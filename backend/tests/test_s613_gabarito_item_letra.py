"""S-613: gabarito com o valor prefixado por "item"
("Gabarito: item B", "Resposta: o item B" -- material comentado
que chama a alternativa de item, como "Item correto: C" ja era
cabeca, S-506) nao era reconhecido: a linha vazava grudada na
alternativa E e a letra era perdida, embora "letra B",
"alternativa B" e "opcao B" apos a cabeca ja valessem. Duplo
com o mesmo prefixo ("item B ou C") continua sem gabarito:
nunca inventar a primeira letra (S-417)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.parsing import parse_questions  # noqa: E402

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def _questao(tail):
    return parse_questions(f"1. {_ENUN}\n{_OPTS}\n{tail}")["questions"][0]


def test_gabarito_item_letra():
    for tail in ("Gabarito: item B", "Resposta: item B",
                 "Resposta: o item B", "Gabarito: o item B."):
        q = _questao(tail)
        assert q["correct"] == "B", tail
        assert q["options"]["E"] == "quinta opcao", tail


def test_duplo_item_nao_inventa_gabarito():
    q = _questao("Gabarito: item B ou C")
    assert q["correct"] is None
    assert q["options"]["E"] == "quinta opcao"


def test_mencao_no_enunciado_nao_vira_gabarito():
    enunciado = ("O item B do edital trata do tema e a resposta "
                 "dele consta do anexo. " + _ENUN)
    r = parse_questions(f"1. {enunciado}\n{_OPTS}\nGabarito: C")
    q = r["questions"][0]
    assert q["correct"] == "C"
    assert "item B do edital" in q["statement"]


if __name__ == "__main__":
    test_gabarito_item_letra()
    test_duplo_item_nao_inventa_gabarito()
    test_mencao_no_enunciado_nao_vira_gabarito()
    print("S-613 OK")
