"""S-490: quantidade nao-inteira no banco do Spider entregava
mais que o pedido: 5.5 passava na faixa 1..20 e o laco
``len(escolhidas) < quantidade`` entregava 6 questoes com
pedidas=5.5; True virava pedido de 1 e texto derrubava com
TypeError cru. Quantidade so vale inteiro (sem bool) em 1..20,
recusada com a mensagem amigavel de sempre.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.services import banco_spider  # noqa: E402


def _q(i):
    return {"id": f"bs-s490-{i}", "lei": "cf88", "artigo": 5,
            "sufixo": "", "enunciado": f"Enunciado valido numero {i}?",
            "alts": {L: f"alternativa {L} da questao {i}"
                     for L in "ABCDE"},
            "gab": "A", "comentario": "CF, art. 5o."}


def _buscar(quantidade):
    banco_spider._BANCO = [_q(i) for i in range(10)]
    try:
        return banco_spider.buscar("cf88", "5", quantidade)
    finally:
        banco_spider._BANCO = None


def test_quantidade_nao_inteira_recusada():
    for invalida in (5.5, 5.0, True, "5", None):
        try:
            _buscar(invalida)
        except ValueError:
            continue
        raise AssertionError(f"quantidade {invalida!r} foi aceita")


def test_quantidade_inteira_segue_valendo():
    r = _buscar(5)
    assert r["entregues"] == 5 and r["pedidas"] == 5, r
    assert r["faltam"] == 0, r


if __name__ == "__main__":
    test_quantidade_nao_inteira_recusada()
    test_quantidade_inteira_segue_valendo()
    print("S-490 OK")
