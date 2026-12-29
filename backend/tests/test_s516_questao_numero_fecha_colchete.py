"""S-516: numeracao solta com fecha-colchete ("1] ...", "2] ...")
nao era inicio de questao -- as questoes fundiam numa so, com as
alternativas deslocadas e o gabarito perdido, embora "1)" e a
alternativa "A]" (S-456) ja valessem. E a mesma numeracao simples
com o fechamento trocado, comum em material copiado/convertido."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.services.parsing import parse_questions

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def test_numero_fecha_colchete_abre_questao():
    texto = (f"1] {_ENUN}\n{_OPTS}\nGabarito: C\n\n"
             f"2] {_ENUN}\n{_OPTS}\nGabarito: D")
    r = parse_questions(texto)
    assert r["found"] == 2
    assert [q["number"] for q in r["questions"]] == [1, 2]
    assert [q["correct"] for q in r["questions"]] == ["C", "D"]
    assert r["questions"][0]["options"]["E"] == "quinta opcao"
