"""S-608: paragrafo abreviado ("par. 2") escapava do escopo.

_citacoes so lia "§"/"paragrafo" por extenso: a explicacao
citando "art. 5, par. 2", "par. 2 do art. 5", "pars. 1 e 2",
"parag. 2" ou "par. unico" -- formas juridicas comuns, como o
"inc." do S-596 -- nao registrava paragrafo nenhum, e a
questao gerada sobre trecho de outro paragrafo (art. 5, § 1)
era aceita citando fora do trecho selecionado. O paragrafo do
trecho segue aceito nas mesmas abreviaturas.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test-s608.db")

from app.services import questoes_geradas as qg  # noqa: E402

LEI = ("Art. 5 Caput cinco, todos sao iguais perante a lei.\n"
       "§ 1 Paragrafo um do artigo cinco aqui.\n"
       "§ 2 Paragrafo dois do artigo cinco aqui.\n")


def _q(explanation):
    return {"statement": "Segundo o trecho, assinale a correta.",
            "answer": "B", "artigo": "art. 5",
            "explanation": explanation,
            "options": {L: f"Afirmativa {L} sobre o trecho selecionado."
                        for L in "ABCDE"}}


def _aceitas(explanation):
    trecho, labels, faltantes = qg.extract_selected(LEI, "5 § 1")
    assert not faltantes, (faltantes, labels)
    out = []
    qg._validar([_q(explanation)], out, set(), 10,
                trecho=trecho, labels=labels)
    return out


def test_par_abreviado_fora_do_trecho_rejeitado():
    for explanation in (
            "Conforme o art. 5, par. 2, a regra vale.",
            "Conforme o par. 2 do art. 5, a regra vale.",
            "Conforme o art. 5, pars. 1 e 2, a regra vale.",
            "Conforme o art. 5, parag. 2, a regra vale.",
            "Conforme o art. 5, par. unico, a regra vale.",
            "Conforme o par. unico do art. 5, a regra vale."):
        assert _aceitas(explanation) == [], explanation


def test_par_abreviado_do_trecho_segue_aceito():
    assert len(_aceitas(
        "Conforme o art. 5, par. 1, a regra vale.")) == 1
    assert len(_aceitas(
        "Conforme o par. 1 do art. 5, a regra vale.")) == 1


if __name__ == "__main__":
    test_par_abreviado_fora_do_trecho_rejeitado()
    test_par_abreviado_do_trecho_segue_aceito()
    print("S-608 OK")
