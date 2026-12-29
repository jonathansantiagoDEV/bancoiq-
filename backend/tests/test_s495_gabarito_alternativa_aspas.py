"""S-495: gabarito com a letra entre aspas apos a palavra
("Gabarito: alternativa \\"C\\"", "Gabarito: letra 'c'") nao era
reconhecido -- vazava grudado na alternativa E, embora
"Gabarito: \\"C\\"" e "resposta e a letra C" ja valessem.
Duplo com aspas segue sem gabarito (S-417)."""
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


def test_alternativa_letra_entre_aspas():
    for tail in ('Gabarito: alternativa "C"', "Gabarito: letra 'c'",
                 'Resposta: opção "C"'):
        q = parse_questions(_questao(tail))["questions"][0]
        assert q["correct"] == "C", tail
        assert q["options"]["E"] == "quinta opcao", tail


def test_alternativa_aspas_duplo_sem_gabarito():
    q = parse_questions(
        _questao('Gabarito: alternativa "B" ou C'))["questions"][0]
    assert q["correct"] is None
    assert q["options"]["E"] == "quinta opcao"
