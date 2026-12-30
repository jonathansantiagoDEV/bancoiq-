"""S-620: alinea abreviada ("al. b") escapava do escopo.

_citacoes so lia "alinea" por extenso (e a letra pelada): a
explicacao citando "art. 5, § 2, II, al. b", "al. b do art. 5"
ou "als. a e b" -- forma juridica comum, como o "inc." do
S-596 e o "par." do S-608 -- nao registrava alinea nenhuma, e
a questao gerada sobre trecho de outra alinea (a) era aceita
citando fora do trecho selecionado. "al."/"als." valem igual
a "alinea"/"alineas", inclusive lista e intervalo; a alinea
do trecho segue aceita nas mesmas abreviaturas.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test-s611.db")

from app.services import questoes_geradas as qg  # noqa: E402

LEI = ("Art. 5 Caput cinco, todos sao iguais perante a lei.\n"
       "§ 2 Paragrafo dois do artigo cinco:\n"
       "II - inciso dois do paragrafo dois:\n"
       "a) alinea a do inciso dois aqui;\n"
       "b) alinea b do inciso dois aqui.\n")


def _q(explanation):
    return {"statement": "Segundo o trecho, assinale a correta.",
            "answer": "B", "artigo": "art. 5",
            "explanation": explanation,
            "options": {L: f"Afirmativa {L} sobre o trecho selecionado."
                        for L in "ABCDE"}}


def _aceitas(explanation):
    trecho, labels, faltantes = qg.extract_selected(
        LEI, "5 § 2 inciso II alinea a")
    assert not faltantes, (faltantes, labels)
    out = []
    qg._validar([_q(explanation)], out, set(), 10,
                trecho=trecho, labels=labels)
    return out


def test_al_abreviada_fora_do_trecho_rejeitada():
    for explanation in (
            "Conforme o art. 5, § 2, II, al. b, a regra vale.",
            "Conforme a al. b do art. 5, a regra vale.",
            "Conforme o art. 5, als. a e b, a regra vale.",
            "Conforme o art. 5, als. a-b, a regra vale."):
        assert _aceitas(explanation) == [], explanation


def test_al_abreviada_do_trecho_segue_aceita():
    assert len(_aceitas(
        "Conforme o art. 5, § 2, II, al. a, a regra vale.")) == 1
    assert len(_aceitas(
        "Conforme a al. a do art. 5, a regra vale.")) == 1


if __name__ == "__main__":
    test_al_abreviada_fora_do_trecho_rejeitada()
    test_al_abreviada_do_trecho_segue_aceita()
    print("S-620 OK")
