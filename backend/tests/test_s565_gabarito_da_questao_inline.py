"""S-565: gabarito inline com a cabeca "Gabarito da questao: B"
(e "Gabarito da prova: B", "Resposta da questao: B") nao era
reconhecido -- vazava grudado na alternativa E e a letra era
perdida, embora "da prova"/"das questoes" ja fossem
qualificador do titulo de tabela (GAB_HEADING) e do nome do
arquivo (S-541), e "da questao" ja fosse cabeca de comentario
(EXPL_START). A anulada com a mesma cabeca tambem vazava;
anulada continua sem gabarito (Curadoria)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.parsing import parse_questions  # noqa: E402

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def _questao(tail):
    return parse_questions(
        f"1. {_ENUN}\n{_OPTS}\n{tail}")["questions"][0]


def test_gabarito_da_questao_e_da_prova_inline():
    for tail in ("Gabarito da questão: B",
                 "Gabarito da prova: B",
                 "Resposta da questão: B",
                 "Resposta da prova: B",
                 "Gabarito das questões: B"):
        q = _questao(tail)
        assert q["correct"] == "B", tail
        assert q["options"]["E"] == "quinta opcao", tail


def test_gabarito_da_questao_anulada_sem_gabarito_e_sem_vazar():
    for tail in ("Gabarito da questão: anulada",
                 "Resposta da questão: anulada"):
        q = _questao(tail)
        assert q["correct"] is None, tail
        assert q["options"]["E"] == "quinta opcao", tail


if __name__ == "__main__":
    test_gabarito_da_questao_e_da_prova_inline()
    test_gabarito_da_questao_anulada_sem_gabarito_e_sem_vazar()
    print("S-565 OK")
