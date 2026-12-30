"""S-576: gabarito duplo com separador de pontuacao ("B; C",
"B | C", "B & C") gravava so a primeira letra em silencio,
embora "B ou C"/"B/C"/"B e/ou C" ja ficassem sem gabarito
(S-417/S-564). Duas respostas aceitas nao sao gabarito simples:
ambiguo fica sem gabarito (Curadoria), nunca inventa. Vale no
inline, na tabela do arquivo separado e na vertical do fim."""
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


def test_duplo_com_pontuacao_sem_gabarito():
    for tail in ("Gabarito: B; C",
                 "Gabarito: B | C",
                 "Gabarito: B & C",
                 "Resposta: B; letra C"):
        q = _questao(tail)
        assert q["correct"] is None, tail
        assert q["options"]["E"] == "quinta opcao", tail


def test_duplo_com_pontuacao_na_tabela_nao_grava_a_primeira():
    assert extract_key("GABARITO\n1-B; C 2-C 3-D") == {2: "C", 3: "D"}
    assert extract_key("1-B | C 2-C 3-D") == {2: "C", 3: "D"}


def test_duplo_com_pontuacao_na_vertical_no_fim_da_prova():
    prova = "\n\n".join(f"{n}. {_ENUN}\n{_OPTS}" for n in (1, 2, 3))
    r = parse_questions(prova + "\n\n1 - B; C\n2 - C\n3 - D")
    assert [q["correct"] for q in r["questions"]] == [None, "C", "D"]
    assert r["questions"][-1]["options"]["E"] == "quinta opcao"


def test_gabarito_simples_com_pontuacao_e_prosa_seguem_valendo():
    assert _questao("Gabarito: B")["correct"] == "B"
    # ";" seguido de prosa nao e segunda letra isolada
    assert _questao("Gabarito: B; segunda opcao")["correct"] == "B"
    assert _questao("Gabarito: B | segunda opcao")["correct"] == "B"


if __name__ == "__main__":
    test_duplo_com_pontuacao_sem_gabarito()
    test_duplo_com_pontuacao_na_tabela_nao_grava_a_primeira()
    test_duplo_com_pontuacao_na_vertical_no_fim_da_prova()
    test_gabarito_simples_com_pontuacao_e_prosa_seguem_valendo()
    print("S-576 OK")
