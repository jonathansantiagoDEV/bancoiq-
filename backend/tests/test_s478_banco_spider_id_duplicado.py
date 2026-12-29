"""S-478: id repetido no banco-spider.json entregava a mesma
questao duas vezes e inflava disponiveis/entregues.

_carregar validava cada item mas nao deduplicava por id: dois
itens validos com o mesmo id (edicao manual/merge do JSON)
entravam os dois em candidatas e buscar entregava a questao
repetida na mesma leva. Fica a primeira ocorrencia.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services import banco_spider  # noqa: E402


def _q(enunciado):
    return {
        "id": "bs-s478-dup", "lei": "cf88", "artigo": 5, "sufixo": "",
        "enunciado": enunciado,
        "alts": {"A": "certo", "B": "errado", "C": "x", "D": "y", "E": "z"},
        "gab": "A", "comentario": "CF art. 5o.",
    }


def test_id_duplicado_entrega_uma_vez():
    banco_spider._BANCO = [_q("Primeira copia do enunciado?"),
                           _q("Segunda copia do enunciado?")]
    try:
        r = banco_spider.buscar("cf88", "5", 5)
    finally:
        banco_spider._BANCO = None
    assert [q["id"] for q in r["questions"]] == ["bs-s478-dup"], r
    assert r["entregues"] == 1 and r["disponiveis"] == 1, r
    assert r["faltam"] == 4, r


if __name__ == "__main__":
    test_id_duplicado_entrega_uma_vez()
    print("S-478 OK")
