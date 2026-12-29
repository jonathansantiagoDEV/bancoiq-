"""S-548: citacao invertida com virgula antes do "do" escapava.

A forma invertida ("inciso III do art. 5", S-297/S-512) so era
lida sem virgula: "O § 2, inciso III, do art. 5" e "O inciso
III, do art. 5" nao capturavam parte nenhuma, e questao citando
trecho fora da selecao passava como ancorada. A virgula antes
do "do" e pontuacao da mesma citacao.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/s548.db")

from app.services import questoes_geradas as qg  # noqa: E402

LEI = ("Art. 5 Caput cinco, todos sao iguais perante a lei.\n"
       "§ 1 Paragrafo um do artigo cinco.\n"
       "III - inciso tres do paragrafo um.\n"
       "§ 2 Paragrafo dois do artigo cinco.\n")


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


def test_invertida_com_virgula_fora_do_trecho_rejeitada():
    # § 2 fora da selecao, mesmo com o inciso III existindo no § 1
    assert _aceitas("O § 2, inciso III, do art. 5, trata da igualdade.",
                    "5 § 1") == []
    assert _aceitas("O inciso III, do art. 5, trata da igualdade.",
                    "5 caput") == []
    assert _aceitas("Os incisos I e II, do art. 5, tratam da igualdade.",
                    "5 caput") == []


def test_invertida_com_virgula_dentro_do_trecho_aceita():
    assert len(_aceitas("O § 1, inciso III, do art. 5, trata da igualdade.",
                        "5 § 1")) == 1
    assert len(_aceitas("O inciso III do art. 5 trata da igualdade.",
                        "5 § 1")) == 1
    citas = qg._citacoes("O § 2, inciso III, do art. 5, trata.")
    assert citas[0]["paragrafo"] == "2", citas
    assert citas[0]["inciso"] == "III", citas


if __name__ == "__main__":
    test_invertida_com_virgula_fora_do_trecho_rejeitada()
    test_invertida_com_virgula_dentro_do_trecho_aceita()
    print("S-548 OK")
