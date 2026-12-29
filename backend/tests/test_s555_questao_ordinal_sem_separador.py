"""S-555: numeracao ordinal SEM separador ("1o Assinale...",
"2a Assinale..." -- o NFKC vira o/a) nao era inicio de questao:
as questoes fundiam numa so e as alternativas deslocavam,
embora "1o)"/"2o." (S-483) e o numero pelado com espaco
("1 Assinale...") ja valessem. E a mesma numeracao simples com
o marcador de ordinal entre o numero e o enunciado."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test_s555.db")

from app.services.parsing import parse_questions  # noqa: E402

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def test_ordinal_sem_separador_separa_as_questoes():
    texto = (f"1º {_ENUN}\n{_OPTS}\nGabarito: C\n\n"
             f"2º {_ENUN}\n{_OPTS}\nGabarito: D\n\n"
             f"3ª {_ENUN}\n{_OPTS}\nGabarito: B")
    r = parse_questions(texto)
    assert r["found"] == 3, r
    assert [q["number"] for q in r["questions"]] == [1, 2, 3]
    assert [q["correct"] for q in r["questions"]] == ["C", "D", "B"]
    for q in r["questions"]:
        assert q["statement"] == _ENUN
        assert q["options"]["E"] == "quinta opcao"


if __name__ == "__main__":
    test_ordinal_sem_separador_separa_as_questoes()
    print("S-555 OK")
