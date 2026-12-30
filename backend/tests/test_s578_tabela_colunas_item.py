"""S-578: tabela de gabarito em colunas com rotulo "Item"/
"Itens" na linha dos numeros ("Item 1 2 3" / "Gabarito B C D")
nao era lida -- arquivo separado devolvia {} e, no fim da
prova, a linha vazava grudada na alternativa E -- embora
"Questao 1 2 3"/"Q 1 2 3" ja valessem (S-372). Item e o nome
da questao em prova de certo/errado; o rotulo sai como os
outros, sem inventar gabarito onde nao ha tabela."""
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


def test_item_nas_colunas_do_arquivo_separado():
    assert extract_key("Item 1 2 3\nGabarito B C D") == \
        {1: "B", 2: "C", 3: "D"}
    assert extract_key("Itens 1 2 3\nResposta B C D") == \
        {1: "B", 2: "C", 3: "D"}
    assert extract_key("GABARITO\nItem | 1 | 2 | 3\nGab | B | C | D") == \
        {1: "B", 2: "C", 3: "D"}


def test_item_nas_colunas_no_fim_da_prova_nao_vaza_na_e():
    prova = "\n\n".join(f"{n}. {_ENUN}\n{_OPTS}" for n in (1, 2, 3))
    r = parse_questions(prova + "\n\nItem 1 2 3\nGabarito B C D")
    assert [q["correct"] for q in r["questions"]] == ["B", "C", "D"]
    assert r["questions"][-1]["options"]["E"] == "quinta opcao"


def test_item_em_prosa_nao_inventa_gabarito():
    assert extract_key("O item 1 trata do tema e o item 2 tambem.") == {}


if __name__ == "__main__":
    test_item_nas_colunas_do_arquivo_separado()
    test_item_nas_colunas_no_fim_da_prova_nao_vaza_na_e()
    test_item_em_prosa_nao_inventa_gabarito()
    print("S-578 OK")
