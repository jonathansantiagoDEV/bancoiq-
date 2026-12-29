"""S-529: gabarito "Resposta oficial: B" / "Resposta definitiva: B"
(e "A resposta oficial e a letra B.") nao era reconhecido --
vazava grudado na alternativa E e a letra era perdida, embora
"Gabarito oficial/definitivo: B" e "Resposta final/correta: B"
(S-517) ja valessem. Sao os mesmos qualificadores na mesma
cabeca; duplo/anulada continuam sem gabarito (Curadoria)."""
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


def test_resposta_qualificada_e_gabarito():
    for tail in ("Resposta oficial: B", "Resposta definitiva: B",
                 "Resposta preliminar: B",
                 "A resposta oficial é a letra B."):
        q = parse_questions(_questao(tail))["questions"][0]
        assert q["correct"] == "B", tail
        assert q["options"]["E"] == "quinta opcao", tail


def test_resposta_qualificada_dupla_e_anulada_sem_gabarito():
    for tail in ("Resposta oficial: B ou C",
                 "Resposta definitiva: anulada"):
        q = parse_questions(_questao(tail))["questions"][0]
        assert q["correct"] is None, tail
        assert q["options"]["E"] == "quinta opcao", tail
