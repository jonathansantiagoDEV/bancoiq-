"""S-669: intervalo de artigos com sufixo escapava do escopo.

_citacoes expandia "arts. 5 a 7" (S-488), mas nao o intervalo
de mesmo numero com sufixos ("arts. 37-A a 37-C"): o fim tem o
mesmo numero do inicio e a expansao era pulada, so o 37-A era
conferido. Questao citando o intervalo inteiro era aceita com
so as pontas selecionadas, sem o 37-B no trecho.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services import questoes_geradas as qg  # noqa: E402

LEI = ("Art. 37-A Caput do trinta e sete A, regra primeira.\n"
       "Art. 37-B Caput do trinta e sete B, regra segunda.\n"
       "Art. 37-C Caput do trinta e sete C, regra terceira.\n")


def _q(explanation):
    return {"statement": "Segundo o trecho selecionado, assinale a correta.",
            "answer": "B", "artigo": "art. 37-A",
            "explanation": explanation,
            "options": {"A": "Primeira afirmativa falsa sobre o trecho.",
                        "B": "Afirmativa verdadeira sobre o trecho selecionado.",
                        "C": "Terceira afirmativa falsa sobre o trecho.",
                        "D": "Quarta afirmativa falsa sobre o trecho.",
                        "E": "Quinta afirmativa falsa sobre o trecho."}}


def _aceitas(explanation, selection):
    trecho, labels, faltantes = qg.extract_selected(LEI, selection)
    assert not faltantes, (faltantes, labels)
    out = []
    qg._validar([_q(explanation)], out, set(), 10,
                trecho=trecho, labels=labels)
    return out


def test_intervalo_sufixo_sem_meio_rejeitado():
    # so as pontas selecionadas; o intervalo cita tambem o 37-B
    for explanation in (
            "Conforme os arts. 37-A a 37-C, valem as tres regras.",
            "Conforme os artigos 37-A até 37-C, valem as regras.",
            "Conforme os arts. 37-A–37-C, valem as tres regras."):
        assert _aceitas(explanation, "37-A, 37-C") == [], explanation


def test_intervalo_sufixo_completo_e_singular_aceitos():
    assert len(_aceitas("Conforme os arts. 37-A a 37-C, valem "
                        "as tres regras do trecho.",
                        "37-A, 37-B, 37-C")) == 1
    assert len(_aceitas("Conforme o art. 37-A, vale a regra "
                        "primeira do trecho.", "37-A")) == 1


if __name__ == "__main__":
    test_intervalo_sufixo_sem_meio_rejeitado()
    test_intervalo_sufixo_completo_e_singular_aceitos()
    print("S-669 OK")
