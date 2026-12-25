"""S-195: apply_key (arquivo de gabarito separado) nao trata gabarito
legado invalido como verdade nem grava CERTO/ERRADO em alternativa vazia.

Mesma classe S-182..S-194: correct_option legado fora de A-E ("F") ou em
alternativa vazia virava "gabarito conflitante" e o gabarito oficial do
arquivo nunca aplicava; ans CERTO/ERRADO gravava A/B mesmo com a
alternativa vazia (questao impossivel marcada answer_verified).
"""
from types import SimpleNamespace

from app.services.answer_key import apply_key


def _q(n=1, atual=None, **opts):
    base = {f"option_{l}": f"texto {l}" for l in "abcde"}
    base.update(opts)
    return SimpleNamespace(
        source_question_number=str(n), correct_option=atual,
        answer_verified=False, needs_review=False, review_reasons="",
        **base)


def test_legado_invalido_nao_conflita_e_oficial_aplica():
    q = _q(atual="F")
    assert apply_key([q], {1: "B"}) == 1
    assert q.correct_option == "B" and q.answer_verified
    assert not q.needs_review


def test_legado_em_alternativa_vazia_nao_conflita():
    q = _q(atual="A", option_a="  ")
    assert apply_key([q], {1: "B"}) == 1
    assert q.correct_option == "B" and not q.needs_review


def test_legado_minusculo_valido_conflita_de_verdade():
    q = _q(atual="c")
    assert apply_key([q], {1: "A"}) == 0
    assert q.correct_option == "c" and q.needs_review
    assert "conflitante" in q.review_reasons


def test_conflito_valido_x_valido_segue_curadoria():
    q = _q(atual="C")
    assert apply_key([q], {1: "A"}) == 0
    assert q.correct_option == "C" and q.needs_review


def test_certo_errado_em_alternativa_vazia_nao_grava():
    q = _q(option_a="", option_b="")
    assert apply_key([q], {1: "CERTO"}) == 0
    assert q.correct_option is None and not q.answer_verified
    q2 = _q(option_a="Certo", option_b="")
    assert apply_key([q2], {1: "ERRADO"}) == 0
    assert q2.correct_option is None and not q2.answer_verified


def test_certo_errado_valido_aplica():
    q = _q(option_a="Certo", option_b="Errado")
    assert apply_key([q], {1: "ERRADO"}) == 1
    assert q.correct_option == "B" and q.answer_verified


def test_mesma_letra_normaliza_caixa_sem_conflito():
    q = _q(atual="b")
    assert apply_key([q], {1: "B"}) == 1
    assert q.correct_option == "B" and not q.needs_review
