"""S-419: gabarito entre colchetes ("Gabarito: [B]", tabela
"1-[B] 2-[A]") era perdido, embora alternativa "[A]" ja seja
formato aceito e gabarito "(B)"/aspas ja valham (S-338/S-373).
Questao ia para a Curadoria sem gabarito estando no arquivo."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.answer_key import extract_key
from app.services.parsing import parse_questions


def _questoes(gab):
    txt = f"""1. Assinale a alternativa correta sobre o tema do enunciado apresentado.
A) primeira opcao
B) segunda opcao
C) terceira opcao
D) quarta opcao
E) quinta opcao
{gab}
2. Assinale a alternativa correta sobre outro tema do enunciado apresentado.
A) primeira opcao
B) segunda opcao
C) terceira opcao
D) quarta opcao
E) quinta opcao
Gabarito: [A]
3. Assinale a alternativa correta sobre mais um tema do enunciado aqui.
A) primeira opcao
B) segunda opcao
C) terceira opcao
D) quarta opcao
E) quinta opcao
Gabarito: [c]
"""
    return parse_questions(txt)["questions"]


def test_inline_colchete():
    qs = _questoes("Gabarito: [B]")
    assert [q["correct"] for q in qs] == ["B", "A", "C"], qs


def test_tabela_colchete():
    assert extract_key("1-[B] 2-[A] 3-[C]") == {1: "B", 2: "A", 3: "C"}
    assert extract_key("GABARITO\n1-[B] 2-[A] 3-[C]") == {1: "B", 2: "A", 3: "C"}
