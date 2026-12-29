"""S-469: cabecalho "[Questao 1]" e "Questao #1" nao eram
reconhecidos -- a prova inteira voltava found=0, embora
"Questao 1" e "[1]" ja valessem. E a mesma cabeca de questao
com colchete em volta ou "#" antes do numero, comum em
material copiado de plataforma/forum."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.parsing import parse_questions

_ENUN = "Assinale a alternativa correta sobre o tema apresentado."
_OPTS = ("A) primeira opcao\nB) segunda opcao\nC) terceira opcao\n"
         "D) quarta opcao\nE) quinta opcao")


def test_questao_entre_colchetes():
    texto = f"[Questao 1] {_ENUN}\n{_OPTS}\nGabarito: C"
    r = parse_questions(texto)
    assert r["found"] == 1
    q = r["questions"][0]
    assert q["number"] == 1
    assert q["statement"] == _ENUN
    assert q["correct"] == "C"


def test_questao_hash_numero():
    texto = (f"Questao #1 {_ENUN}\n{_OPTS}\nGabarito: C\n\n"
             f"Questao #2 {_ENUN}\n{_OPTS}\nGabarito: D")
    r = parse_questions(texto)
    assert r["found"] == 2
    assert [q["number"] for q in r["questions"]] == [1, 2]
    assert [q["correct"] for q in r["questions"]] == ["C", "D"]
    assert r["questions"][0]["statement"] == _ENUN
