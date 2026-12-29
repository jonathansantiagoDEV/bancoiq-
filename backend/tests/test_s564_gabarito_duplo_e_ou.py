"""S-564: gabarito duplo escrito "B e/ou C" (e variantes
"B, ou C", "B ou opcao C", "B ou a letra C") gravava uma das
letras em silencio -- B nas tres primeiras e C na ultima --
embora o duplo simples "B ou C"/"B e C"/"B/C" ja ficasse sem
gabarito (S-417). Duas respostas aceitas nao sao gabarito
simples: ambiguo fica sem gabarito (Curadoria), nunca inventa.
Vale tambem na tabela de pares do arquivo separado."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.answer_key import extract_key  # noqa: E402
from app.services.parsing import parse_questions  # noqa: E402

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def _questao(tail):
    return parse_questions(
        f"1. {_ENUN}\n{_OPTS}\n{tail}")["questions"][0]


def test_duplo_e_ou_e_variantes_sem_gabarito():
    for tail in ("Gabarito: B e/ou C",
                 "Gabarito: B e / ou C",
                 "Gabarito: B, ou C",
                 "Gabarito: B ou opção C",
                 "Gabarito: B ou a letra C",
                 "Resposta: B e/ou C"):
        q = _questao(tail)
        assert q["correct"] is None, tail
        assert q["options"]["E"] == "quinta opcao", tail


def test_duplo_e_ou_na_tabela_nao_grava_a_primeira():
    assert extract_key("GABARITO\n1-B e/ou C 2-C 3-D") == {2: "C", 3: "D"}
    assert extract_key("1-B e/ou C 2-C 3-D") == {2: "C", 3: "D"}


def test_duplo_e_ou_na_tabela_vertical_no_fim_da_prova():
    prova = "\n\n".join(f"{n}. {_ENUN}\n{_OPTS}" for n in (1, 2, 3))
    r = parse_questions(prova + "\n\n1 - B e/ou C\n2 - C\n3 - D")
    assert [q["correct"] for q in r["questions"]] == [None, "C", "D"]
    assert r["questions"][-1]["options"]["E"] == "quinta opcao"


def test_gabarito_simples_e_prosa_seguem_valendo():
    assert _questao("Gabarito: B")["correct"] == "B"
    # "ou seja" nao e segunda letra: gabarito simples continua
    assert _questao("Gabarito: B ou seja, segunda opcao")["correct"] == "B"


if __name__ == "__main__":
    test_duplo_e_ou_e_variantes_sem_gabarito()
    test_duplo_e_ou_na_tabela_nao_grava_a_primeira()
    test_duplo_e_ou_na_tabela_vertical_no_fim_da_prova()
    test_gabarito_simples_e_prosa_seguem_valendo()
    print("S-564 OK")
