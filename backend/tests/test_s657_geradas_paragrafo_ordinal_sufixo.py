"""S-657: paragrafo com ordinal antes do sufixo escapava do escopo.

_citacoes lia "§ 6-A"/"paragrafo 6-A" com sufixo, mas nao a
grafia oficial com ordinal ("§ 6o-A", "paragrafo 6o-A do
art. 37"): o ordinal entre o numero e o hifen fazia o sufixo
sumir e a citacao virava o § 6o pelado. Questao sobre o
§ 6o-A era aceita com so o § 6o selecionado -- e a legitima,
com o § 6o-A selecionado, era rejeitada.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services import questoes_geradas as qg  # noqa: E402

LEI = ("Art. 37 Caput trinta e sete, a administracao publica "
       "obedecera aos principios constitucionais.\n"
       "§ 6 As pessoas juridicas responderao pelos danos "
       "causados por seus agentes.\n"
       "§ 6-A Regra distinta, incluida depois no paragrafo "
       "com sufixo.\n")


def _q(explanation):
    return {"statement": "Segundo o trecho selecionado, assinale a correta.",
            "answer": "B", "artigo": "art. 37",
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


def test_paragrafo_ordinal_sufixo_fora_do_trecho_rejeitado():
    # so o § 6o selecionado; a explicacao cita o § 6o-A
    assert _aceitas("Conforme o art. 37, § 6º-A, vale a regra "
                    "distinta do sufixo.", "37 § 6") == []
    assert _aceitas("O parágrafo 6º-A do art. 37 traz a regra "
                    "distinta do sufixo.", "37 § 6") == []
    # so o § 6o-A selecionado; a explicacao cita o § 6o pelado
    assert _aceitas("Conforme o art. 37, § 6º, ha responsabilidade "
                    "pelos danos.", "37 § 6-A") == []


def test_paragrafo_ordinal_sufixo_no_trecho_aceito():
    assert len(_aceitas("Conforme o art. 37, § 6º-A, vale a regra "
                        "distinta do sufixo.", "37 § 6-A")) == 1
    assert len(_aceitas("O parágrafo 6º-A do art. 37 traz a regra "
                        "distinta do sufixo.", "37 § 6-A")) == 1
    assert len(_aceitas("Conforme o art. 37, § 6º, ha "
                        "responsabilidade pelos danos.",
                        "37 § 6")) == 1


if __name__ == "__main__":
    test_paragrafo_ordinal_sufixo_fora_do_trecho_rejeitado()
    test_paragrafo_ordinal_sufixo_no_trecho_aceito()
    print("S-657 OK")
