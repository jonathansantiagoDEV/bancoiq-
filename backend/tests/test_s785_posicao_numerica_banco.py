"""S-785: comentario/enunciado do banco do Spider que cita a
posicao NUMERICA da alternativa ("alternativa 4", "alternativa
n. 4", "opcao de numero 4", "item n. 4") tambem so continua
certo na ordem original: o _balancear embaralha e a posicao
passa a ser outra. A ordinal ("quarta alternativa", S-749) era
detectada no banco e a numerica nas geradas (S-770); no banco a
numerica passava. Prosa sem posicao segue balanceada.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.services import banco_spider  # noqa: E402

_ALTS = {L: f"opcao {L} distinta e longa" for L in "ABCDE"}


def _item(id_, enunciado, comentario):
    return {"id": id_, "lei": "cf88", "artigo": 5,
            "enunciado": enunciado, "alts": dict(_ALTS), "gab": "D",
            "comentario": comentario,
            "parte": {"kind": "caput", "id": None}}


def _buscar(item):
    banco_spider._BANCO = [item]
    try:
        return banco_spider.buscar("cf88", "5", 5)["questions"][0]
    finally:
        banco_spider._BANCO = None


def test_posicao_numerica_no_comentario_mantem_ordem():
    for comentario in (
            "A alternativa 4 reproduz o caput do art. 5o.",
            "A alternativa nº 4 reproduz o caput do art. 5o.",
            "A opção de número 4 reproduz o caput do art. 5o.",
            "O item nº 4 reproduz o caput do art. 5o.",
            "A assertiva numero 2 nao reproduz o caput."):
        q = _buscar(_item("n1", "Assinale a correta sobre a igualdade.",
                          comentario))
        assert q["answer"] == "D", (comentario, q)
        assert q["options"] == _ALTS, (comentario, q)


def test_posicao_numerica_no_enunciado_mantem_ordem():
    q = _buscar(_item(
        "n2", "Sobre a alternativa 4, assinale o que e correto.",
        "O caput garante a igualdade de todos perante a lei."))
    assert q["answer"] == "D", q
    assert q["options"] == _ALTS, q


def test_prosa_sem_posicao_segue_balanceada():
    # sem citacao de posicao o gabarito continua apontando para o
    # texto certo, esteja ele na letra que estiver
    q = _buscar(_item(
        "n3", "Assinale a correta sobre a igualdade.",
        "O caput, no prazo de 4 dias, garante a igualdade de "
        "todos perante a lei brasileira vigente."))
    assert q["options"][q["answer"]] == _ALTS["D"], q
    assert set(q["options"].values()) == set(_ALTS.values()), q
