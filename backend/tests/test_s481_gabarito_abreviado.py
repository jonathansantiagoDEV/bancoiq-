"""S-481: gabarito abreviado ("Gab.: C", "Resp.: D"), comum em
material comentado, nao era reconhecido -- a linha vazava
grudada na alternativa E e a letra era perdida, embora
"Gabarito: C" ja valesse. Abreviatura explicita com separador
e a mesma cabeca; duplo continua sem gabarito (S-417)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.services.parsing import parse_questions

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def _questao(tail):
    return f"1. {_ENUN}\n{_OPTS}\n{tail}"


def test_gab_resp_abreviados():
    for tail in ("Gab.: C", "Gab: C", "Resp.: C", "Resp: C"):
        q = parse_questions(_questao(tail))["questions"][0]
        assert q["correct"] == "C", tail
        assert q["options"]["E"] == "quinta opcao", tail


def test_gab_abreviado_anulada_e_duplo_sem_gabarito():
    q = parse_questions(_questao("Gab.: anulada"))["questions"][0]
    assert q["correct"] is None
    assert q["options"]["E"] == "quinta opcao"
    q = parse_questions(_questao("Gab.: B ou C"))["questions"][0]
    assert q["correct"] is None
    assert q["options"]["E"] == "quinta opcao"
