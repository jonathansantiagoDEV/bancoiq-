"""S-560: intervalo de partes com hifen escapava do escopo.

S-524 expandiu o intervalo com "a/ao" ("incisos I a III",
"§§ 1 a 3", "alineas a a c"), mas a forma com hifen colado
("incisos I-III", "§§ 1-3", "alineas a-c", inclusive invertida
"incisos I-III do art. 5") so conferia a primeira parte -- ou
nenhuma, no plural com palavra: questao citando trecho fora da
selecao passava como ancorada. Hifen espacado e pontuacao de
prosa, nao intervalo; sufixo de inciso/paragrafo (I-A, § 1-A)
segue sendo trecho proprio, nao faixa.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-s560.db")

from app.services import questoes_geradas as qg  # noqa: E402

LEI = ("Art. 5 Caput cinco, todos sao iguais perante a lei.\n"
       "I - inciso um do artigo cinco.\n"
       "II - inciso dois do artigo cinco.\n"
       "III - inciso tres do artigo cinco.\n"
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


def test_intervalo_hifen_fora_do_trecho_rejeitado():
    assert _aceitas("Os incisos I-III do art. 5 tratam da igualdade.",
                    "5 inciso I") == []
    assert _aceitas("O art. 5, incisos I-III, trata da igualdade.",
                    "5 inciso I") == []
    assert _aceitas("O art. 5, §§ 1-3, trata da igualdade.",
                    "5 § 1") == []
    assert _aceitas("Os §§ 1-3 do art. 5 tratam da igualdade.",
                    "5 § 1") == []
    citas = qg._citacoes("art. 5, alineas a-c")
    assert {c["alinea"] for c in citas if c["alinea"]} == {"a", "b", "c"}, citas


def test_intervalo_hifen_dentro_do_trecho_aceito():
    assert len(_aceitas("Os incisos I-III do art. 5 tratam da igualdade.",
                        "5 I-III")) == 1
    assert len(_aceitas("O art. 5, §§ 1-3, trata da igualdade.",
                        "5 §§")) == 1
    # sufixo nao e intervalo: I-A/§ 1-A seguem trecho proprio
    citas = qg._citacoes("art. 5, inciso I-A e § 1-A")
    assert {c["inciso"] for c in citas if c["inciso"]} == {"I-A"}, citas
    assert {c["paragrafo"] for c in citas if c["paragrafo"]} == {"1-A"}, citas
    # hifen espacado e pontuacao, nao faixa de paragrafos
    citas = qg._citacoes("art. 5, § 1 - 3 meses de prazo")
    assert {c["paragrafo"] for c in citas if c["paragrafo"]} == {"1"}, citas


if __name__ == "__main__":
    test_intervalo_hifen_fora_do_trecho_rejeitado()
    test_intervalo_hifen_dentro_do_trecho_aceito()
    print("S-560 OK")
