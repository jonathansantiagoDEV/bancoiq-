"""S-730: explicacao "Gabarito oficial: B" passava nas geradas.

_LETRA_EXPLICACAO_RE (S-584/S-632/S-682/S-694/S-706/S-718)
recusava "Gabarito: B"/"Resposta correta e B", mas nao o rotulo
com qualificador entre o substantivo e a letra que o banco do
Spider ja tratava (S-721): "Gabarito oficial: B", "Resposta
oficial: B", "Gabarito definitivo: B", "Resposta definitiva: B",
"Resposta final e B", "Gabarito oficial e a B". A questao gerada
era entregue e o _balancear trocava as letras, deixando o
gabarito comentado apontando para outra alternativa. Prosa sem
letra ("Gabarito oficial: a igualdade...", "Resposta oficial
sera publicada...") segue aceita -- letra maiuscula colada na
forma e exigida.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test_s730.db")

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
            "Gabarito oficial: B, conforme o art. 5.",
            "Resposta oficial: B, conforme o art. 5.",
            "Gabarito definitivo: B, conforme o art. 5.",
            "Resposta definitiva: B, conforme o art. 5.",
            "Resposta final é B, conforme o art. 5.",
            "Gabarito oficial é a B, conforme o art. 5."):
        assert _aceitas(explanation) == [], explanation


def test_prosa_sem_letra_segue_aceita():
    assert len(_aceitas(
        "Gabarito oficial: a igualdade perante a lei, art. 5.")) == 1
    assert len(_aceitas(
        "Resposta oficial será publicada pela banca, art. 5.")) == 1
    assert len(_aceitas(
        "Resposta final é a igualdade perante a lei, art. 5.")) == 1


if __name__ == "__main__":
    test_explicacao_citando_letra_rejeitada()
    test_prosa_sem_letra_segue_aceita()
    print("S-730 OK")
