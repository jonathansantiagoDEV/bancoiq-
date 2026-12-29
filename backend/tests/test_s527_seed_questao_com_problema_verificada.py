"""S-527: item do seed com problema estrutural entrava verificado.

_apply_item so conferia o gabarito: item com alternativas
duplicadas/faltando ou enunciado curto gravava
answer_verified=True e needs_review=False, embora
curadoria.problemas() aponte o defeito -- questao impossivel
entregue como conferida, fora da Curadoria. Com problema, o
gabarito do seed fica gravado mas nao verificado e a questao vai
para revisao com o motivo; item limpo (inclusive Certo/Errado
A/B) segue verificado. Idem ao preencher gabarito em questao
existente com problema (_preencher_vazios).
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.models import Question  # noqa: E402
from app.services import seed  # noqa: E402

ENUNCIADO = "Enunciado completo da questao de teste do seed aqui?"


def _item(alts, gab="A", enunciado=ENUNCIADO):
    return {"id": 1, "enunciado": enunciado, "alts": alts, "gab": gab,
            "comentario": "Comentario da questao."}


def _nova(item):
    q = Question(owner_id="t", source_file_id=1)
    seed._apply_item(q, item)
    return q


def test_seed_com_problema_nao_verifica_e_vai_para_revisao():
    duplicada = _nova(_item({"A": "mesmo texto", "B": "mesmo texto",
                             "C": "outro", "D": "mais um", "E": "ultimo"}))
    assert duplicada.correct_option == "A"
    assert duplicada.answer_verified is False
    assert duplicada.needs_review is True
    assert "duplicadas" in duplicada.review_reasons

    faltando = _nova(_item({"A": "certo texto", "B": "errado texto"}))
    assert faltando.answer_verified is False
    assert faltando.needs_review is True

    curta = _nova(_item({L: f"texto {L}" for L in "ABCDE"},
                        enunciado="Curta?"))
    assert curta.answer_verified is False
    assert curta.needs_review is True


def test_seed_limpo_segue_verificado():
    boa = _nova(_item({L: f"texto {L}" for L in "ABCDE"}))
    assert boa.answer_verified is True and boa.needs_review is False
    certo_errado = _nova(_item({"A": "Certo", "B": "Errado"}))
    assert certo_errado.answer_verified is True
    assert certo_errado.needs_review is False


def test_preencher_gabarito_com_problema_nao_verifica():
    q = Question(owner_id="t", source_file_id=1)
    q.statement = ENUNCIADO
    q.option_a = q.option_b = "mesmo texto"
    q.option_c, q.option_d, q.option_e = "outro", "mais um", "ultimo"
    q.correct_option = None
    q.needs_review = True
    q.review_reasons = "gabarito ausente ou inválido no seed"
    seed._preencher_vazios(q, _item({L: f"texto {L}" for L in "ABCDE"}))
    assert q.correct_option == "A"
    assert q.answer_verified is not True
    assert q.needs_review is True


if __name__ == "__main__":
    test_seed_com_problema_nao_verifica_e_vai_para_revisao()
    test_seed_limpo_segue_verificado()
    test_preencher_gabarito_com_problema_nao_verifica()
    print("S-527 OK")
