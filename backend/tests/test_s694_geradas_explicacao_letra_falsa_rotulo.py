"""S-694: explicacao "B e falsa"/"Certa: B" passava nas geradas.

_LETRA_EXPLICACAO_RE (S-584/S-632/S-682) recusava "alternativa
B"/"Correta: B"/"B esta correta"/"B e a alternativa correta",
mas nao as formas com falsa/verdadeira ("B e falsa", "A e C sao
falsas", "B e a verdadeira", "Falsas: A e C") nem o rotulo
singular com dois-pontos ("Errada: A", "Certa: B",
"Alternativa: B", "Letra: B") que o banco do Spider ja tratava
(S-685). A questao gerada era entregue e o _balancear trocava
as letras, deixando o gabarito comentado apontando para outra
alternativa. Prosa sem letra ("A igualdade e verdadeira...",
"Certa: a igualdade...", "Falsa e a alegacao...") segue
aceita -- letra maiuscula colada na forma e exigida.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test_s694.db")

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
            "B é falsa, conforme o art. 5.",
            "A e C são falsas, conforme o art. 5.",
            "B é a verdadeira, conforme o art. 5.",
            "Falsas: A e C, conforme o art. 5.",
            "Errada: A, conforme o art. 5.",
            "Certa: B, conforme o art. 5.",
            "Alternativa: B, conforme o art. 5.",
            "Letra: B, conforme o art. 5."):
        assert _aceitas(explanation) == [], explanation


def test_prosa_sem_letra_segue_aceita():
    assert len(_aceitas(
        "A igualdade é verdadeira, conforme o art. 5.")) == 1
    assert len(_aceitas(
        "Certa: a igualdade perante a lei, conforme o art. 5.")) == 1
    assert len(_aceitas(
        "Falsa é a alegação contrária, conforme o art. 5.")) == 1


if __name__ == "__main__":
    test_explicacao_citando_letra_rejeitada()
    test_prosa_sem_letra_segue_aceita()
    print("S-694 OK")
