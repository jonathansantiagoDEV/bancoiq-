"""S-584: explicacao citando a letra em forma nao detectada passava.

_explicacao_coerente recusava "alternativa B"/"gabarito e B"/
"resposta e B" (a letra muda no _balancear e a explicacao passa
a apontar para outra alternativa), mas "a alternativa correta
e a B", "Correta: B" e "B esta correta" escapavam: a questao
gerada era entregue com o gabarito comentado citando a letra
original, ja embaralhada. Explicacao sem letra, citando o texto
da correta, segue aceita.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services import questoes_geradas as qg  # noqa: E402

LEI = ("Art. 5 Caput cinco, todos sao iguais perante a lei.\n"
       "Art. 6 Texto do artigo seis da lei selecionada aqui.\n")


def _q(explanation):
    return {"statement": "Segundo o trecho selecionado, assinale a correta.",
            "answer": "B", "artigo": "art. 5",
            "explanation": explanation,
            "options": {"A": "Primeira afirmativa falsa sobre o trecho.",
                        "B": "Afirmativa verdadeira sobre o trecho selecionado.",
                        "C": "Terceira afirmativa falsa sobre o trecho.",
                        "D": "Quarta afirmativa falsa sobre o trecho.",
                        "E": "Quinta afirmativa falsa sobre o trecho."}}


def _aceitas(explanation):
    trecho, labels, faltantes = qg.extract_selected(LEI, "5")
    assert not faltantes, (faltantes, labels)
    out = []
    qg._validar([_q(explanation)], out, set(), 10,
                trecho=trecho, labels=labels)
    return out


def test_explicacao_citando_letra_rejeitada():
    for explanation in (
            "A alternativa correta é a B, conforme o art. 5.",
            "Correta: B, conforme o art. 5.",
            "B está correta, conforme o art. 5."):
        assert _aceitas(explanation) == [], explanation


def test_explicacao_sem_letra_segue_aceita():
    assert len(_aceitas(
        "O art. 5 garante igualdade perante a lei a todos.")) == 1
    # "a alternativa correta e a <texto>" nao cita letra nenhuma
    assert len(_aceitas(
        "A alternativa correta é a igualdade perante a lei, "
        "conforme o art. 5.")) == 1


if __name__ == "__main__":
    test_explicacao_citando_letra_rejeitada()
    test_explicacao_sem_letra_segue_aceita()
    print("S-584 OK")
