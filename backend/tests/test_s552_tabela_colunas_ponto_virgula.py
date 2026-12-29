"""S-552: tabela de gabarito em colunas separada por ";" ou ","
("Questao;1;2;3" / "Gabarito;B;C;D", exportacao de planilha) nao
era lida -- as linhas vazavam grudadas na alternativa E da ultima
questao e nenhum gabarito era aplicado, embora a mesma tabela com
"|" ou espacos ja valesse (S-372). No arquivo de gabarito separado
(extract_key) o resultado era {}."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test_s552.db")

from app.services.answer_key import extract_key  # noqa: E402
from app.services.parsing import parse_questions  # noqa: E402

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")
_PROVA = "\n\n".join(f"{n}. {_ENUN}\n{_OPTS}" for n in (1, 2, 3))


def test_colunas_ponto_virgula_e_virgula_aplicam_gabarito():
    for tabela in ("Questão;1;2;3\nGabarito;B;C;D",
                   "Questão,1,2,3\nGabarito,B,C,D",
                   "GABARITO\nQuestão;1;2;3\nGabarito;B;C;D"):
        r = parse_questions(_PROVA + "\n\n" + tabela)
        assert r["found"] == 3, (tabela, r)
        assert [q["correct"] for q in r["questions"]] == ["B", "C", "D"], tabela
        assert r["questions"][-1]["options"]["E"] == "quinta opcao", tabela


def test_colunas_ponto_virgula_no_arquivo_separado():
    assert extract_key("Questão;1;2;3\nGabarito;B;C;D") == {1: "B", 2: "C", 3: "D"}
    assert extract_key("Questão,1,2,3\nGabarito,B,C,D") == {1: "B", 2: "C", 3: "D"}


def test_colunas_com_anulada_nao_inventa():
    # X ocupa a posicao e fica sem gabarito (Curadoria), nao desloca
    r = parse_questions(_PROVA + "\n\nQuestão;1;2;3\nGabarito;X;C;D")
    assert [q["correct"] for q in r["questions"]] == [None, "C", "D"]


if __name__ == "__main__":
    test_colunas_ponto_virgula_e_virgula_aplicam_gabarito()
    test_colunas_ponto_virgula_no_arquivo_separado()
    test_colunas_com_anulada_nao_inventa()
    print("S-552 OK")
