"""S-507: cabeca "(1)" nao era questao (found=0), embora "[1]"
ja valesse no fallback do S-380. Como o "[n]"/romano, "(n)" so
entra quando o leitor normal nao acha questao nenhuma: item
"(1)/(2)" dentro do enunciado de questao numerada nao vira
questao nova nem rouba as alternativas."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/bancoiq-test.db")

from app.services.parsing import parse_questions

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def test_parenteses_abre_questao():
    texto = (f"(1) {_ENUN}\n{_OPTS}\nGabarito: C\n\n"
             f"(2) {_ENUN}\n{_OPTS}\nGabarito: D")
    r = parse_questions(texto)
    assert r["found"] == 2
    assert [q["number"] for q in r["questions"]] == [1, 2]
    assert [q["correct"] for q in r["questions"]] == ["C", "D"]
    for q in r["questions"]:
        assert q["statement"] == _ENUN
        assert q["options"]["E"] == "quinta opcao"


def test_item_parenteses_no_enunciado_nao_vira_questao():
    enun = ("Considere os itens: (1) primeiro item do enunciado e "
            "(2) segundo item do enunciado. " + _ENUN)
    texto = (f"1. {enun}\n{_OPTS}\nGabarito: C\n\n"
             f"2. {_ENUN}\n{_OPTS}\nGabarito: D")
    r = parse_questions(texto)
    assert r["found"] == 2
    assert [q["correct"] for q in r["questions"]] == ["C", "D"]
    assert "(1) primeiro item" in r["questions"][0]["statement"]
