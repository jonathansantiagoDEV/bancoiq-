"""S-501: citacao plural por extenso ("artigos 37 e 38",
"artigos 5 a 7") so conferia o primeiro artigo.

A expansao de lista/intervalo (S-465/S-488) so ligava quando o
texto comecava com "arts"; com "artigos" o segundo artigo, fora
do trecho selecionado, passava na validacao de escopo.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/bancoiq-s501.db")

from app.services import questoes_geradas as qg  # noqa: E402

LEI = "\n".join(
    f"Art. {n} Texto do artigo {n} da lei selecionada aqui."
    for n in (5, 6, 7))


def _q(explanation):
    return {"statement": "Segundo o trecho selecionado, assinale a correta.",
            "answer": "B", "artigo": "art. 5",
            "explanation": explanation,
            "options": {"A": "Primeira afirmativa falsa sobre o trecho.",
                        "B": "Afirmativa verdadeira sobre o trecho selecionado.",
                        "C": "Terceira afirmativa falsa sobre o trecho.",
                        "D": "Quarta afirmativa falsa sobre o trecho.",
                        "E": "Quinta afirmativa falsa sobre o trecho."}}


def _aceitas(explanation, selecao):
    trecho, labels, faltantes = qg.extract_selected(LEI, selecao)
    assert not faltantes, (selecao, faltantes, labels)
    out = []
    qg._validar([_q(explanation)], out, set(), 10,
                trecho=trecho, labels=labels)
    return out


def test_artigos_por_extenso_fora_do_trecho_rejeitada():
    assert _aceitas("Os artigos 5 e 7 tratam do tema do trecho.",
                    "5") == []
    assert _aceitas("Os artigos 5 a 7 tratam do tema do trecho.",
                    "5, 6") == []
    assert [c["num"] for c in qg._citacoes("artigos 5, 6 e 7")] == [5, 6, 7]


def test_artigos_por_extenso_dentro_do_trecho_aceita():
    assert len(_aceitas("Os artigos 5 e 7 tratam do tema do trecho.",
                        "5, 7")) == 1
    assert len(_aceitas("Os artigos 5 a 7 tratam do tema do trecho.",
                        "5, 6, 7")) == 1


if __name__ == "__main__":
    test_artigos_por_extenso_fora_do_trecho_rejeitada()
    test_artigos_por_extenso_dentro_do_trecho_aceita()
    print("S-501 OK")
