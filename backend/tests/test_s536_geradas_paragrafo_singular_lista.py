"""S-536: lista de paragrafos com singular escapava do escopo.

S-512/S-524 expandiram "§§ 1 e 2"/"paragrafos 1 e 2" e o
intervalo, mas a forma singular com numero pelado ("art. 5,
§ 1 e 2", "paragrafo 1 e 2", "§ 1 e 2 do art. 5") so conferia
o primeiro paragrafo: questao citando o § 2 fora da selecao
passava como ancorada. Numero seguido de unidade ("§ 1 e 2
meses") e prosa, nao paragrafo.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/bancoiq-s536.db")

from app.services import questoes_geradas as qg  # noqa: E402

LEI = ("Art. 5 Caput cinco, todos sao iguais perante a lei.\n"
       "§ 1 Paragrafo um do artigo cinco.\n"
       "§ 2 Paragrafo dois do artigo cinco.\n"
       "§ 3 Paragrafo tres do artigo cinco.\n")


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


def test_lista_singular_fora_do_trecho_rejeitada():
    assert _aceitas("O art. 5, § 1 e 2, trata da igualdade.",
                    "5 § 1") == []
    assert _aceitas("O art. 5, paragrafo 1 e 2, trata da igualdade.",
                    "5 § 1") == []
    assert _aceitas("Os § 1 e 2 do art. 5 tratam da igualdade.",
                    "5 § 1") == []
    assert _aceitas("O art. 5, § 1, 2 e 3, trata da igualdade.",
                    "5 § 1") == []


def test_lista_singular_dentro_do_trecho_aceita():
    assert len(_aceitas("O art. 5, § 1 e 2, trata da igualdade.",
                        "5 §§")) == 1
    # unidade depois do numero pelado e prosa, nao paragrafo
    assert len(_aceitas("O art. 5, § 1, fixa prazo de 2 meses.",
                        "5 § 1")) == 1
    citas = qg._citacoes("art. 5, § 1 e 2")
    assert {c["paragrafo"] for c in citas if c["paragrafo"]} == {"1", "2"}, citas
    citas = qg._citacoes("art. 5, § 1 e 2 meses de prazo")
    assert {c["paragrafo"] for c in citas if c["paragrafo"]} == {"1"}, citas


if __name__ == "__main__":
    test_lista_singular_fora_do_trecho_rejeitada()
    test_lista_singular_dentro_do_trecho_aceita()
    print("S-536 OK")
