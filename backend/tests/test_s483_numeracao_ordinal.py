"""S-483: numeracao ordinal solta ("1o) ...", "2o. ...", com
o ordinal masculino) nao era inicio de questao -- as questoes
fundiam numa so, embora "Questao 1o" e "1)" ja valessem. E a
mesma numeracao simples com o marcador de ordinal entre o
numero e o separador."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.services.parsing import parse_questions

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def test_ordinal_parentese_e_ponto():
    texto = (f"1º) {_ENUN}\n{_OPTS}\nGabarito: C\n\n"
             f"2º. {_ENUN}\n{_OPTS}\nGabarito: D\n\n"
             f"3º) {_ENUN}\n{_OPTS}\nGabarito: B")
    r = parse_questions(texto)
    assert r["found"] == 3
    assert [q["number"] for q in r["questions"]] == [1, 2, 3]
    assert [q["correct"] for q in r["questions"]] == ["C", "D", "B"]
    for q in r["questions"]:
        assert q["statement"] == _ENUN
        assert q["options"]["E"] == "quinta opcao"
