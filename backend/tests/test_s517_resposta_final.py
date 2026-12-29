"""S-517: gabarito "Resposta final: B" (e "A resposta final e a
letra B.") nao era reconhecido -- vazava grudado na alternativa E
e a letra era perdida, embora "Gabarito final: B" e "Resposta
correta: B" ja valessem. "final" e o mesmo qualificador da mesma
cabeca; duplo continua sem gabarito (S-417, Curadoria)."""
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


def test_resposta_final_e_gabarito():
    for tail in ("Resposta final: B", "Resposta final: letra B",
                 "A resposta final é a letra B."):
        q = parse_questions(_questao(tail))["questions"][0]
        assert q["correct"] == "B", tail
        assert q["options"]["E"] == "quinta opcao", tail


def test_resposta_final_dupla_e_anulada_sem_gabarito():
    for tail in ("Resposta final: B ou C", "Resposta final: anulada"):
        q = parse_questions(_questao(tail))["questions"][0]
        assert q["correct"] is None, tail
        assert q["options"]["E"] == "quinta opcao", tail
