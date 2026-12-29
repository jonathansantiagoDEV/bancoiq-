"""S-512: parte plural citada ANTES do artigo escapava do escopo.

S-465 expandiu o plural depois ("art. 5, incisos I e II"), mas a
forma invertida ("incisos I e II do art. 5", "§§ 1 e 2 do art. 5",
"paragrafos 1 e 2...", "alineas a e b...") nao casava o padrao de
parte antes do artigo (so singular) e a citacao entrava sem parte
nenhuma: questao citando trecho nao selecionado passava.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.services import questoes_geradas as qg  # noqa: E402

LEI = ("Art. 5 Caput cinco, todos sao iguais perante a lei.\n"
       "I - inciso um do artigo cinco.\n"
       "II - inciso dois do artigo cinco.\n"
       "a) alinea a do inciso dois.\n"
       "b) alinea b do inciso dois.\n"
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


def test_plural_antes_fora_do_trecho_rejeitada():
    assert _aceitas("Os incisos I e II do art. 5 tratam da igualdade.",
                    "5 caput") == []
    # so a primeira parte selecionada: a segunda continua fora
    assert _aceitas("Os incisos I e II do art. 5 tratam da igualdade.",
                    "5 I") == []
    assert _aceitas("Os §§ 1º e 2º do art. 5 tratam da igualdade.",
                    "5 § 1") == []
    assert _aceitas("Os parágrafos 1 e 2 do art. 5 tratam da igualdade.",
                    "5 § 1") == []
    assert _aceitas(
        "As alíneas a e b do art. 5, inciso II, tratam da igualdade.",
        "5 caput") == []


def test_plural_antes_dentro_do_trecho_aceita():
    assert len(_aceitas("Os incisos I e II do art. 5 tratam da igualdade.",
                        "5 incisos")) == 1
    assert len(_aceitas("Os §§ 1º e 2º do art. 5 tratam da igualdade.",
                        "5 §§")) == 1
    assert len(_aceitas("Os parágrafos 1 e 2 do art. 5 tratam da igualdade.",
                        "5 §§")) == 1
    assert len(_aceitas("O inciso I do art. 5 trata da igualdade.",
                        "5 I")) == 1


if __name__ == "__main__":
    test_plural_antes_fora_do_trecho_rejeitada()
    test_plural_antes_dentro_do_trecho_aceita()
    print("S-512 OK")
