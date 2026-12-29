"""S-540: gabarito anulado com a cabeca "Resposta correta/certa:
anulada" (e "Alternativa correta: anulada") nao era reconhecido
como anulada -- vazava grudado na alternativa E, embora a mesma
cabeca com letra ("Resposta correta: B", S-361/S-506) e a anulada
com outros qualificadores ("Resposta definitiva: anulada", S-529)
ja valessem. Anulada continua sem gabarito (Curadoria)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.parsing import parse_questions

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def _questao(tail):
    return parse_questions(
        f"1. {_ENUN}\n{_OPTS}\n{tail}")["questions"][0]


def test_resposta_correta_anulada_sem_gabarito_e_sem_vazar():
    for tail in ("Resposta correta: anulada",
                 "Resposta certa: anulada",
                 "Alternativa correta: anulada"):
        q = _questao(tail)
        assert q["correct"] is None, tail
        assert q["options"]["E"] == "quinta opcao", tail


def test_resposta_correta_com_letra_segue_valendo():
    q = _questao("Resposta correta: B")
    assert q["correct"] == "B"
    assert q["options"]["E"] == "quinta opcao"
