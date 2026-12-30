"""S-596: inciso abreviado ("inc. XXIII") escapava do escopo.

_citacoes so lia "inciso" por extenso (e o romano pelado): a
explicacao citando "art. 5, inc. XXIII" ou "inc. XXIII do
art. 5" -- forma juridica comum -- nao registrava inciso
nenhum, e a questao gerada sobre trecho de outro inciso
(art. 5, I) era aceita citando fora do trecho selecionado.
"inc."/"incs." valem igual a "inciso"/"incisos", inclusive
lista e intervalo; o inciso do trecho segue aceito.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services import questoes_geradas as qg  # noqa: E402

LEI = ("Art. 5 Caput do artigo cinco, todos sao iguais.\n"
       "I - primeiro inciso do artigo cinco aqui.\n"
       "II - segundo inciso do artigo cinco aqui.\n")


def _q(explanation):
    return {"statement": "Segundo o trecho, assinale a correta.",
            "answer": "B", "artigo": "art. 5, I",
            "explanation": explanation,
            "options": {L: f"Afirmativa {L} sobre o trecho selecionado."
                        for L in "ABCDE"}}


def _aceitas(explanation):
    trecho, labels, faltantes = qg.extract_selected(LEI, "5 inciso I")
    assert not faltantes, (faltantes, labels)
    out = []
    qg._validar([_q(explanation)], out, set(), 10,
                trecho=trecho, labels=labels)
    return out


def test_inc_abreviado_fora_do_trecho_rejeitado():
    for explanation in (
            "Conforme o art. 5, inc. XXIII, a regra vale.",
            "Conforme o inc. XXIII do art. 5, a regra vale.",
            "Conforme o art. 5, incs. I e II, a regra vale.",
            "Conforme o art. 5, inc. I-II, a regra vale."):
        assert _aceitas(explanation) == [], explanation


def test_inc_abreviado_do_trecho_segue_aceito():
    assert len(_aceitas(
        "Conforme o art. 5, inc. I, a regra vale.")) == 1
    assert len(_aceitas(
        "Conforme o inc. I do art. 5, a regra vale.")) == 1


if __name__ == "__main__":
    test_inc_abreviado_fora_do_trecho_rejeitado()
    test_inc_abreviado_do_trecho_segue_aceito()
    print("S-596 OK")
