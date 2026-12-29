"""S-524: intervalo de partes citado escapava do escopo.

S-465/S-512 expandiram lista de partes ("incisos I e II",
"§§ 1 e 2"), mas intervalo ("incisos I a III", "§§ 1 a 3",
"alineas a a c", tambem antes do artigo) nao expandia: no plural
com palavra a citacao entrava sem parte nenhuma e nos §§ so o
primeiro numero era conferido -- questao citando trecho fora da
selecao passava como ancorada.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services import questoes_geradas as qg  # noqa: E402

LEI = ("Art. 5 Caput cinco, todos sao iguais perante a lei.\n"
       "I - inciso um do artigo cinco.\n"
       "II - inciso dois do artigo cinco.\n"
       "III - inciso tres do artigo cinco.\n"
       "a) alinea a do inciso tres.\n"
       "b) alinea b do inciso tres.\n"
       "c) alinea c do inciso tres.\n"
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


def test_intervalo_partes_fora_do_trecho_rejeitada():
    assert _aceitas("Os incisos I a III do art. 5 tratam da igualdade.",
                    "5 I") == []
    assert _aceitas("O art. 5, incisos I a III, trata da igualdade.",
                    "5 caput") == []
    assert _aceitas("O art. 5, §§ 1 a 3, trata da igualdade.",
                    "5 § 1") == []
    assert _aceitas("Os §§ 1 a 3 do art. 5 tratam da igualdade.",
                    "5 § 1") == []
    assert _aceitas("As alineas a a c do art. 5 tratam da igualdade.",
                    "5 caput") == []
    # intervalo invertido cita os mesmos trechos
    assert _aceitas("O art. 5, incisos III a I, trata da igualdade.",
                    "5 I") == []


def test_intervalo_partes_dentro_do_trecho_aceita():
    assert len(_aceitas("Os incisos I a III do art. 5 tratam da igualdade.",
                        "5 incisos")) == 1
    assert len(_aceitas("O art. 5, §§ 1 a 3, trata da igualdade.",
                        "5 §§")) == 1
    assert len(_aceitas("O inciso I do art. 5 trata da igualdade.",
                        "5 I")) == 1
    citas = qg._citacoes("art. 5, alineas a a c")
    assert {c["alinea"] for c in citas if c["alinea"]} == {"a", "b", "c"}, citas


if __name__ == "__main__":
    test_intervalo_partes_fora_do_trecho_rejeitada()
    test_intervalo_partes_dentro_do_trecho_aceita()
    print("S-524 OK")
