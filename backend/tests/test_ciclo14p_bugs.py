from types import SimpleNamespace
from app.services import curadoria
from app.services.answer_key import apply_key
from app.services.parsing import parse_questions

def test_enunciado_vazado_limpa_e_marca():
    t="Nos termos da lei, assinale a correta. Questão 12, Tipo 001): alternativa A. Comentário: porque sim."
    limpo=curadoria.limpar_campo(t)
    assert "alternativa A" not in limpo and "Comentário" not in limpo
    q={"statement":t,"options":{l:"x" for l in "ABCDE"},"correct":"C"}
    assert any("vazado" in p for p in curadoria.problemas(q))

def test_rodape_fcc_alternativa():
    assert curadoria.limpar_campo("texto da alternativa 2 DPEAM-Conhec.Gerais2")=="texto da alternativa"

def test_apply_key_nao_sobrescreve_conflito():
    q=SimpleNamespace(source_question_number="1",option_a="a",option_b="b",option_c="c",option_d="d",option_e="e",correct_option="C",answer_verified=False,needs_review=False,review_reasons="")
    assert apply_key([q],{1:"A"})==0
    assert q.correct_option=="C" and q.needs_review and "conflitante" in q.review_reasons

def test_assunto_quebrado_nao_vaza():
    txt="""Questão 1 - Direito Administrativo - Improbidade
administrativa
Segundo a Lei de Improbidade, assinale a alternativa correta sobre o tema.
A) primeira alternativa
B) segunda alternativa
C) terceira alternativa
D) quarta alternativa
E) quinta alternativa
Gabarito: B
"""
    qs=parse_questions(txt)["questions"]
    assert qs and not qs[0]["statement"].startswith("administrativa")
    assert qs[0]["topic"].endswith("administrativa")
