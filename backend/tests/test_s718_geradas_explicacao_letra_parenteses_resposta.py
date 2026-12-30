"""S-718: explicacao "(B) e a resposta"/"Verdadeira e B" passava.

_LETRA_EXPLICACAO_RE (S-584/S-632/S-682/S-694/S-706) recusava
"(B) esta correta"/"(B) e falsa"/"B e a resposta"/"Erradas sao
A e C", mas nao as formas que o banco do Spider ja tratava
(S-709): letra entre/fechando parenteses com resposta/gabarito
("(B) e a resposta", "B) e o gabarito"), palavra interposta com
falsa/verdadeira ("A, portanto, e falsa") nem rotulo invertido
("Verdadeira e B", "Certo e B"). A questao gerada era entregue
e o _balancear trocava as letras, deixando o gabarito comentado
apontando para outra alternativa. Prosa sem letra ("Verdadeira
e a igualdade...", "A, portanto, e a igualdade...") segue
aceita -- letra maiuscula colada na forma e exigida.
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
            "(B) é a resposta, conforme o art. 5.",
            "B) é o gabarito, conforme o art. 5.",
            "A, portanto, é falsa, conforme o art. 5.",
            "C, logo, é verdadeira, conforme o art. 5.",
            "Verdadeira é B, conforme o art. 5.",
            "Certo é B, conforme o art. 5."):
        assert _aceitas(explanation) == [], explanation


def test_prosa_sem_letra_segue_aceita():
    assert len(_aceitas(
        "Verdadeira é a igualdade perante a lei, art. 5.")) == 1
    assert len(_aceitas(
        "A, portanto, é a igualdade perante a lei, art. 5.")) == 1
    assert len(_aceitas(
        "Certo é que todos são iguais, conforme o art. 5.")) == 1


if __name__ == "__main__":
    test_explicacao_citando_letra_rejeitada()
    test_prosa_sem_letra_segue_aceita()
    print("S-718 OK")
