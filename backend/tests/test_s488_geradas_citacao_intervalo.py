"""S-488: citacao em intervalo ("arts. 5 a 7") so conferia o
primeiro artigo: questao gerada citando faixa que inclui artigo
fora do trecho selecionado passava na validacao de escopo.
O intervalo inteiro precisa ser conferido, artigo a artigo.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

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


def test_intervalo_fora_do_trecho_rejeitada():
    # so o art. 5 selecionado: a faixa 5 a 7 cita 6 e 7 de fora
    assert _aceitas("Os arts. 5 a 7 tratam do tema do trecho.",
                    "5") == []
    assert _aceitas("Os arts. 5 ao 7 tratam do tema do trecho.",
                    "5, 6") == []


def test_intervalo_dentro_do_trecho_aceita():
    assert len(_aceitas("Os arts. 5 a 7 tratam do tema do trecho.",
                        "5, 6, 7")) == 1
    assert len(_aceitas("O art. 5 trata do tema do trecho.",
                        "5")) == 1


if __name__ == "__main__":
    test_intervalo_fora_do_trecho_rejeitada()
    test_intervalo_dentro_do_trecho_aceita()
    print("S-488 OK")
