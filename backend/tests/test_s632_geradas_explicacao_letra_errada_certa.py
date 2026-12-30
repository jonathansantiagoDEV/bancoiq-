"""S-632: explicacao citando letra errada/certa passava nas geradas.

_LETRA_EXPLICACAO_RE (S-584) recusava "alternativa B"/"Correta: B"/
"B esta correta", mas nao "A esta errada", "Alternativa certa: B",
"A certa e a B", "B e a certa" nem "Erradas: A e C": a questao
gerada era entregue e o _balancear trocava as letras, deixando o
gabarito comentado apontando para outras alternativas. Prosa sem
letra ("A lei esta errada...", "A certa e a igualdade...") segue
aceita -- letra maiuscula colada na forma e exigida.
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
            "A está errada, conforme o art. 5.",
            "A e C estão erradas, conforme o art. 5.",
            "Erradas: A e C, conforme o art. 5.",
            "Alternativa certa: B, conforme o art. 5.",
            "A certa é a B, conforme o art. 5.",
            "B é a certa, conforme o art. 5."):
        assert _aceitas(explanation) == [], explanation


def test_prosa_sem_letra_segue_aceita():
    assert len(_aceitas(
        "A lei está errada ao prever isso, conforme o art. 5.")) == 1
    assert len(_aceitas(
        "A certa é a igualdade perante a lei, conforme o art. 5.")) == 1
    assert len(_aceitas(
        "Resposta certa: a igualdade perante a lei, art. 5.")) == 1


if __name__ == "__main__":
    test_explicacao_citando_letra_rejeitada()
    test_prosa_sem_letra_segue_aceita()
    print("S-632 OK")
