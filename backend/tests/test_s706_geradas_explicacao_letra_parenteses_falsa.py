"""S-706: explicacao "(B) e falsa"/"Erradas sao A e C" passava.

_LETRA_EXPLICACAO_RE (S-584/S-632/S-682/S-694) recusava
"B e falsa"/"Falsas: A e C"/"Certa: B", mas nao as formas que
o banco do Spider ja tratava (S-697): letra entre/fechando
parenteses com falsa/verdadeira ("(B) e falsa", "B) e a
verdadeira") nem o rotulo sem dois-pontos ("Errada e A",
"Falsa e A", "Erradas sao A e C", "Falsas sao A e C"). A
questao gerada era entregue e o _balancear trocava as letras,
deixando o gabarito comentado apontando para outra
alternativa. Prosa sem letra ("Falsa e a alegacao...",
"Erradas sao as afirmacoes...") segue aceita -- letra
maiuscula colada na forma e exigida.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test_s706.db")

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
            "(B) é falsa, conforme o art. 5.",
            "B) é a verdadeira, conforme o art. 5.",
            "Errada é A, conforme o art. 5.",
            "Falsa é A, conforme o art. 5.",
            "Erradas são A e C, conforme o art. 5.",
            "Falsas são A e C, conforme o art. 5."):
        assert _aceitas(explanation) == [], explanation


def test_prosa_sem_letra_segue_aceita():
    assert len(_aceitas(
        "Falsa é a alegação contrária, conforme o art. 5.")) == 1
    assert len(_aceitas(
        "Erradas são as afirmações contrárias, conforme o art. 5.")) == 1


if __name__ == "__main__":
    test_explicacao_citando_letra_rejeitada()
    test_prosa_sem_letra_segue_aceita()
    print("S-706 OK")
