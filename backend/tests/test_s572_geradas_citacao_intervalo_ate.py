"""S-572: citacao em intervalo com "ate" escapava do escopo.

S-488/S-501 expandiram "arts. 5 a 7"/"artigos 5 a 7" e S-524/
S-560 os intervalos de partes com "a/ao"/hifen, mas a forma
com "ate" ("arts. 5 ate 7", "incisos I ate III do art. 5",
"§§ 1 ate 3") so conferia a primeira ponta -- ou nenhuma, no
plural com palavra: questao gerada citando artigo/trecho fora
da selecao passava como ancorada no trecho.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-s572.db")

from app.services import questoes_geradas as qg  # noqa: E402

LEI = ("Art. 5 Caput cinco, todos sao iguais perante a lei.\n"
       "I - inciso um do artigo cinco.\n"
       "II - inciso dois do artigo cinco.\n"
       "III - inciso tres do artigo cinco.\n"
       "§ 1 Paragrafo um do artigo cinco.\n"
       "§ 2 Paragrafo dois do artigo cinco.\n"
       "§ 3 Paragrafo tres do artigo cinco.\n"
       "Art. 6 Texto do artigo seis da lei selecionada aqui.\n"
       "Art. 7 Texto do artigo sete da lei selecionada aqui.\n")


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


def test_intervalo_ate_fora_do_trecho_rejeitado():
    assert _aceitas("Os arts. 5 até 7 tratam do tema do trecho.",
                    "5") == []
    assert _aceitas("Os artigos 5 até 7 tratam do tema do trecho.",
                    "5, 6") == []
    assert _aceitas("O art. 5, incisos I até III, trata da igualdade.",
                    "5 inciso I") == []
    assert _aceitas("Os incisos I até III do art. 5 tratam da igualdade.",
                    "5 inciso I") == []
    assert _aceitas("O art. 5, §§ 1 até 3, trata da igualdade.",
                    "5 § 1") == []


def test_intervalo_ate_dentro_do_trecho_aceito():
    assert len(_aceitas("Os arts. 5 até 7 tratam do tema do trecho.",
                        "5, 6, 7")) == 1
    assert len(_aceitas("O art. 5, incisos I até III, trata da igualdade.",
                        "5 I-III")) == 1
    assert len(_aceitas("O art. 5, §§ 1 até 3, trata da igualdade.",
                        "5 §§")) == 1
    # "ate" de prosa depois de artigo singular nao vira intervalo
    citas = qg._citacoes("art. 5, com prazo de até 7 dias para cumprir")
    assert [c["num"] for c in citas] == [5], citas


if __name__ == "__main__":
    test_intervalo_ate_fora_do_trecho_rejeitado()
    test_intervalo_ate_dentro_do_trecho_aceito()
    print("S-572 OK")
