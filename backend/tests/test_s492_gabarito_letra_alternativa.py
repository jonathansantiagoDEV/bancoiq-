"""S-492: cabeca curta "Letra: C" / "Letra C" / "Alternativa: C"
(material comentado) nao era reconhecida -- vazava grudada na
alternativa E e a letra era perdida, embora "Gabarito: C" e
"alternativa correta: C" ja valessem. Letra sem separador so
vale sozinha/com pontuacao (prosa "Letra C do artigo..." nao
inventa gabarito); duplo continua sem gabarito (S-417)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.parsing import parse_questions

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def _questao(tail):
    return f"1. {_ENUN}\n{_OPTS}\n{tail}"


def test_letra_alternativa_cabeca_curta():
    for tail in ("Letra: C", "Letra C", "Letra C.", "Alternativa: C"):
        q = parse_questions(_questao(tail))["questions"][0]
        assert q["correct"] == "C", tail
        assert q["options"]["E"] == "quinta opcao", tail


def test_letra_prosa_e_duplo_sem_gabarito():
    q = parse_questions(
        _questao("Letra C do artigo quinto trata do tema."))["questions"][0]
    assert q["correct"] is None
    q = parse_questions(_questao("Letra: B ou C"))["questions"][0]
    assert q["correct"] is None
    assert q["options"]["E"] == "quinta opcao"
