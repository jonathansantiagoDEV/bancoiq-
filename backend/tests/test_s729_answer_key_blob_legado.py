"""S-729: apply_key (gabarito em arquivo separado) com campo
legado fora de texto derrubava a aplicacao inteira com
TypeError: source_question_number BLOB/int no re.sub cru,
alternativa BLOB no .strip(), correct_option BLOB idem e
review_reasons BLOB no `in`/join do conflito. S-195 saneou
gabarito invalido em texto — nao-texto ficou.

Padrao S-535/S-655: nao-texto vale vazio/ausente naquele campo
(numero inteiro legado vale como numero); o resto do lote
aplica normal, sem inventar gabarito.
"""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.answer_key import apply_key


def _q(numero="1", atual=None, **opts):
    base = {f"option_{l}": f"texto {l}" for l in "abcde"}
    base.update(opts)
    return SimpleNamespace(
        source_question_number=numero, correct_option=atual,
        answer_verified=False, needs_review=False, review_reasons="",
        **base)


def test_numero_blob_pula_sem_derrubar_lote():
    ruim = _q(numero=b"\xff")
    boa = _q(numero="2")
    assert apply_key([ruim, boa], {1: "B", 2: "C"}) == 1
    assert ruim.correct_option is None
    assert boa.correct_option == "C" and boa.answer_verified


def test_numero_inteiro_legado_aplica():
    q = _q(numero=3)
    assert apply_key([q], {3: "D"}) == 1
    assert q.correct_option == "D"


def test_alternativa_blob_vale_vazia():
    q = _q(option_b=b"\xff")
    assert apply_key([q], {1: "B"}) == 0
    assert q.correct_option is None and not q.answer_verified


def test_gabarito_blob_vale_ausente_e_aplica():
    q = _q(atual=b"C")
    assert apply_key([q], {1: "A"}) == 1
    assert q.correct_option == "A" and not q.needs_review


def test_conflito_com_motivos_blob_nao_derruba():
    q = _q(atual="C")
    q.review_reasons = b"\xff"
    assert apply_key([q], {1: "A"}) == 0
    assert q.needs_review and "conflitante" in q.review_reasons


if __name__ == "__main__":
    test_numero_blob_pula_sem_derrubar_lote()
    test_numero_inteiro_legado_aplica()
    test_alternativa_blob_vale_vazia()
    test_gabarito_blob_vale_ausente_e_aplica()
    test_conflito_com_motivos_blob_nao_derruba()
    print("S-729 OK")
