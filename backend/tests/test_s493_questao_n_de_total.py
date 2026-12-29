"""S-493: cabeca "Questao 1 de 60" (numero de total, simulado/
plataforma) sujava o enunciado com "de 60" na frente, embora
"Questao 1/60" ja fosse limpo (S-480). So sai com separador ou
fim de linha apos o total: "Questao 1 de 2024, assinale..." e
referencia no enunciado e fica intacta."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.parsing import parse_questions

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def test_questao_numero_de_total():
    texto = (f"Questão 1 de 60. {_ENUN}\n{_OPTS}\nGabarito: C\n\n"
             f"Questão 2 de 60:\n{_ENUN}\n{_OPTS}\nGabarito: D")
    r = parse_questions(texto)
    assert r["found"] == 2
    assert [q["number"] for q in r["questions"]] == [1, 2]
    assert [q["correct"] for q in r["questions"]] == ["C", "D"]
    for q in r["questions"]:
        assert q["statement"] == _ENUN


def test_de_ano_no_enunciado_fica():
    enun = "de 2024, assinale a alternativa correta sobre o tema."
    r = parse_questions(f"Questão 1 {enun}\n{_OPTS}\nGabarito: C")
    assert r["found"] == 1
    assert r["questions"][0]["statement"] == f"1 {enun}" or \
        enun in r["questions"][0]["statement"]
