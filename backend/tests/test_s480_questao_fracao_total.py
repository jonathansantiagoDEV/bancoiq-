"""S-480: cabeca "Questao 1/60" (numero/total, comum em
simulado e plataforma) sujava o enunciado com "/60" grudado
na frente. O "/total" e so a posicao na prova, nao texto da
questao; fracao dentro do enunciado continua intacta."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.services.parsing import parse_questions

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def test_questao_numero_barra_total_mesma_linha():
    texto = (f"Questao 1/60 {_ENUN}\n{_OPTS}\nGabarito: C\n\n"
             f"Questão 2/60 - {_ENUN}\n{_OPTS}\nGabarito: D")
    r = parse_questions(texto)
    assert r["found"] == 2
    assert [q["number"] for q in r["questions"]] == [1, 2]
    assert [q["correct"] for q in r["questions"]] == ["C", "D"]
    for q in r["questions"]:
        assert q["statement"] == _ENUN


def test_questao_numero_barra_total_linha_propria():
    texto = f"Questão 01 / 60:\n{_ENUN}\n{_OPTS}\nGabarito: C"
    r = parse_questions(texto)
    assert r["found"] == 1
    q = r["questions"][0]
    assert q["number"] == 1
    assert q["statement"] == _ENUN
    assert q["correct"] == "C"


def test_fracao_dentro_do_enunciado_fica():
    enun = ("Sabendo que 1/60 dos candidatos faltou, assinale a "
            "alternativa correta sobre o tema apresentado.")
    r = parse_questions(f"Questao 1/60. {enun}\n{_OPTS}")
    assert r["found"] == 1
    assert r["questions"][0]["statement"] == enun
