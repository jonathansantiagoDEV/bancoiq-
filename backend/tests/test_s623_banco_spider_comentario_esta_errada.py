"""S-623: comentario "A esta errada" quebrava apos o balanceamento.

_CITA_LETRA_RE (S-575/S-599/S-611) pegava "D esta correta" e
"D e a correta", mas nao a forma simetrica das erradas
("A esta errada", "B e C estao erradas", "A, B e C estao
incorretas", "E e incorreta"): buscar() embaralhava as
letras e o comentario passava a apontar para outras
alternativas. Letra maiuscula exigida -- "A lei esta errada"
e prosa (a letra nao esta colada no verbo) e segue
balanceada.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test-s611.db")

from app.services import banco_spider  # noqa: E402


def _q(id_, comentario):
    return {"id": id_, "lei": "cf88", "artigo": 5, "sufixo": "",
            "enunciado": f"Enunciado da questao {id_}?",
            "alts": {L: f"texto {L} da questao {id_}" for L in "ABCDE"},
            "gab": "D", "comentario": comentario}


def _buscar(q):
    original = banco_spider._BANCO
    try:
        banco_spider._BANCO = [q]
        r = banco_spider.buscar("cf88", "5", 1)
        assert r["entregues"] == 1, r
        return r["questions"][0]
    finally:
        banco_spider._BANCO = original


def test_comentario_citando_letra_preserva_ordem_original():
    for comentario in (
            "A está errada, conforme o trecho selecionado.",
            "B e C estão erradas, conforme o trecho selecionado.",
            "A, B e C estão incorretas, conforme o trecho.",
            "E é incorreta, conforme o trecho selecionado."):
        entregue = _buscar(_q("bs-s623-letra", comentario))
        assert entregue["answer"] == "D", entregue
        assert entregue["options"]["D"].startswith("texto D"), entregue
        assert entregue["explanation"] == comentario, entregue


def test_prosa_sem_letra_segue_balanceada():
    entregue = _buscar(_q(
        "bs-s623-sem-letra",
        "A lei está errada ao prever isso, conforme o trecho."))
    assert entregue["answer"] == "A", entregue
    assert entregue["options"]["A"].startswith("texto D"), entregue


if __name__ == "__main__":
    test_comentario_citando_letra_preserva_ordem_original()
    test_prosa_sem_letra_segue_balanceada()
    print("S-623 OK")
