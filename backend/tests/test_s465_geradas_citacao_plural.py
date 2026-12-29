"""S-465: citacao plural/multipla de parte escapava do escopo.

_citacoes so lia a PRIMEIRA parte: "art. 5, incisos I e II" e
"art. 5, alineas a e b" nao geravam inciso/alinea nenhum (passavam
com selecao so do caput) e "art. 5, I e II" / "art. 5, § 1 e § 2"
so conferiam a primeira parte (a segunda, fora do trecho, passava).
Questao gerada so pode citar o que o aluno selecionou.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/bancoiq-s465.db")

from app.services import questoes_geradas as qg  # noqa: E402

LEI = ("Art. 5 Caput cinco, todos sao iguais perante a lei.\n"
       "I - inciso um do artigo cinco.\n"
       "II - inciso dois do artigo cinco.\n"
       "§ 1 Paragrafo um do artigo cinco.\n"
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


def test_plural_fora_do_trecho_rejeitada():
    # selecao so do caput: plural nao pode liberar inciso/alinea
    assert _aceitas("O art. 5, incisos I e II, trata da igualdade.",
                    "5 caput") == []
    assert _aceitas("O art. 5, alineas a e b, trata da igualdade.",
                    "5 caput") == []
    # so a primeira parte selecionada: a segunda continua fora
    assert _aceitas("O art. 5, I e II, trata da igualdade.", "5 I") == []
    assert _aceitas("O art. 5, § 1 e § 2, trata da igualdade.",
                    "5 § 1") == []


def test_plural_dentro_do_trecho_aceita():
    assert len(_aceitas("O art. 5, incisos I e II, trata da igualdade.",
                        "5 incisos")) == 1
    assert len(_aceitas("O art. 5, I e II, trata da igualdade.",
                        "5 I II")) == 1
    assert len(_aceitas("O art. 5, § 1 e § 2, trata da igualdade.",
                        "5 §§")) == 1
    assert len(_aceitas("O art. 5 garante a igualdade perante a lei.",
                        "5 caput")) == 1


if __name__ == "__main__":
    test_plural_fora_do_trecho_rejeitada()
    test_plural_dentro_do_trecho_aceita()
    print("S-465 OK")
