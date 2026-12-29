"""S-479: _completar_com_leitor repetia questao do leitor
automatico que ja tinha entrado como extra.

A completacao (S-241) descartava extra igual a questao da IA,
mas nao extra igual a outro extra: enunciado repetido no
arquivo (cabecalho/rodape relido) entrava duas vezes no
resultado, inflando found e importando duplicata sem gabarito.
Enunciado vazio nao deduplica (sem texto nao da para afirmar
que e a mesma, padrao banco.deduplicar_questoes).
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/bancoiq-s479.db")

from app.services import pipeline  # noqa: E402


def test_extra_repetido_entra_uma_vez():
    ai = {"questions": [
        {"statement": "Questao da IA sobre prazo legal vigente?",
         "correct": "A", "explanation": "fundamento"}],
        "found": 1, "with_answer": 1, "with_explanation": 1}
    heur = {"questions": [
        {"statement": "Questao repetida do leitor automatico aqui?",
         "correct": None},
        {"statement": "Questao repetida do leitor automatico aqui?",
         "correct": None},
        {"statement": "Outra questao distinta do leitor automatico?",
         "correct": None}],
        "found": 3, "with_answer": 0, "with_explanation": 0}
    completo, extras = pipeline._completar_com_leitor(ai, heur)
    enunciados = [q["statement"] for q in completo["questions"]]
    assert len(enunciados) == len(set(enunciados)) == 3, completo
    assert completo["found"] == 3 and extras == 2, completo
    assert completo["with_answer"] == 1, completo


if __name__ == "__main__":
    test_extra_repetido_entra_uma_vez()
    print("S-479 OK")
