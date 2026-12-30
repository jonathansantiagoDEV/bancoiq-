"""S-682: explicacao "B e a alternativa correta" passava nas geradas.

_LETRA_EXPLICACAO_RE (S-584/S-632) recusava "alternativa B"/
"Correta: B"/"B esta correta"/"B e a certa", mas nao as formas
com palavra interposta ou parenteses que o banco do Spider ja
tratava (S-635/S-648/S-660): "B, portanto, e a correta", "B e a
alternativa/opcao/letra correta", "B e a unica (alternativa)
correta", "(B) esta correta", "B) esta correta", "B e a
resposta" e "B e o gabarito". A questao gerada era entregue e o
_balancear trocava as letras, deixando o gabarito comentado
apontando para outra alternativa. Prosa sem letra ("A igualdade
e a alternativa correta...", "A, portanto, e a igualdade...")
segue aceita -- letra maiuscula colada na forma e exigida.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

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
            "B, portanto, é a correta, conforme o art. 5.",
            "B é a alternativa correta, conforme o art. 5.",
            "B é a opção certa, conforme o art. 5.",
            "B é a letra correta, conforme o art. 5.",
            "B é a única correta, conforme o art. 5.",
            "B é a única alternativa correta, conforme o art. 5.",
            "(B) está correta, conforme o art. 5.",
            "B) está correta, conforme o art. 5.",
            "B é a resposta, conforme o art. 5.",
            "B é o gabarito, conforme o art. 5."):
        assert _aceitas(explanation) == [], explanation


def test_prosa_sem_letra_segue_aceita():
    assert len(_aceitas(
        "A igualdade é a alternativa correta, conforme o art. 5.")) == 1
    assert len(_aceitas(
        "A, portanto, é a igualdade perante a lei, art. 5.")) == 1
    assert len(_aceitas(
        "A resposta é a igualdade perante a lei, conforme o art. 5.")) == 1


if __name__ == "__main__":
    test_explicacao_citando_letra_rejeitada()
    test_prosa_sem_letra_segue_aceita()
    print("S-682 OK")
