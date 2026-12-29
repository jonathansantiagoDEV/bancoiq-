"""S-506: gabarito "Item correto: C" / "Correta: C" (material
comentado) nao era reconhecido -- vazava grudado na alternativa
E e a letra era perdida, embora "Resposta correta: C" e
"Alternativa correta: C" ja valessem. Prosa ("Correta a
interpretacao...") nao inventa gabarito e duplo continua sem
gabarito (S-417)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/bancoiq-test.db")

from app.services.parsing import parse_questions

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def _questao(tail):
    return f"1. {_ENUN}\n{_OPTS}\n{tail}"


def test_item_correto_e_correta():
    for tail in ("Item correto: C", "Item correto: letra C",
                 "Correta: C", "Correta: letra C", "Correto: C",
                 "Opção correta: C", "A correta é a letra C",
                 "Correta é a C"):
        q = parse_questions(_questao(tail))["questions"][0]
        assert q["correct"] == "C", tail
        assert q["options"]["E"] == "quinta opcao", tail


def test_prosa_e_duplo_sem_gabarito():
    q = parse_questions(_questao(
        "Correta a interpretação do dispositivo legal citado."
    ))["questions"][0]
    assert q["correct"] is None
    q = parse_questions(_questao("Correta: B ou C"))["questions"][0]
    assert q["correct"] is None
    assert q["options"]["E"] == "quinta opcao"
