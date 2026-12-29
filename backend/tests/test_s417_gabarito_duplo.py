"""S-417: gabarito duplo ("Gabarito: B ou C", duas respostas
aceitas) virava so a primeira letra em silencio — gabarito
inventado. Ambiguo = sem gabarito (Curadoria), como ja faz o
CSV (S-363). Vale inline, arquivo de gabarito e IA."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services import ai_extract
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
Gabarito: A
3. Assinale a alternativa correta sobre mais um tema do enunciado aqui.
A) primeira opcao
B) segunda opcao
C) terceira opcao
D) quarta opcao
E) quinta opcao
Gabarito: C
"""
    return parse_questions(txt)["questions"]


def test_inline_duplo_nao_inventa_primeira_letra():
    for gab in ("Gabarito: B ou C", "Gabarito: B/C",
                "Gabarito: letra B ou C", "Resposta: B e C"):
        qs = _questoes(gab)
        assert qs[0]["correct"] is None, (gab, qs[0])
        assert [q["correct"] for q in qs[1:]] == ["A", "C"], gab


def test_inline_simples_continua_valendo():
    assert _questoes("Gabarito: B")[0]["correct"] == "B"
    # "ou seja" nao e segunda letra
    assert _questoes("Gabarito: B, ou seja, a segunda")[0]["correct"] == "B"


def test_arquivo_de_gabarito_duplo_fora():
    chave = extract_key("1: B ou C\n2: A\n3: D")
    assert 1 not in chave, chave
    assert chave.get(2) == "A" and chave.get(3) == "D", chave


def test_ia_duplo_fora():
    r = ai_extract._merge([{"questions": [{
        "number": 1,
        "statement": "Enunciado suficientemente longo da questao.",
        "options": {"A": "um", "B": "dois", "C": "tres",
                    "D": "quatro", "E": "cinco"},
        "answer": "B ou C"}]}])
    assert r["questions"][0]["correct"] is None, r
