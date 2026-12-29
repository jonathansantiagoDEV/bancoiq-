"""S-561: questao etiquetada cf88-b nunca era entregue.

cf88 e cf88-b sao a mesma Constituicao em duas entradas do
catalogo e buscar() canoniza o pedido (cf88-b -> cf88), mas o
lado do item nao era canonizado: questao valida do banco com
lei="cf88-b" nao casava nem com pedido cf88 nem com cf88-b e
sumia da busca do artigo certo (mesma classe do pai canonico,
S-549). Outra lei segue sem casar.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-s561.db")

from app.services import banco_spider  # noqa: E402


def _q(id_, lei):
    return {"id": id_, "lei": lei, "artigo": 5, "sufixo": "",
            "enunciado": "Enunciado da questao de teste?",
            "alts": {L: f"texto {L}" for L in "ABCDE"},
            "gab": "A", "comentario": "CF art. 5o."}


def test_item_cf88b_entregue_nos_dois_pedidos():
    original = banco_spider._BANCO
    try:
        banco_spider._BANCO = [_q("bs-s561-b", "cf88-b")]
        assert banco_spider._questao_valida(banco_spider._BANCO[0])
        for pedido in ("cf88", "cf88-b"):
            r = banco_spider.buscar(pedido, "5", 1)
            assert r["entregues"] == 1, (pedido, r)
            assert r["questions"][0]["id"] == "bs-s561-b", r
    finally:
        banco_spider._BANCO = original


def test_outra_lei_segue_sem_casar():
    original = banco_spider._BANCO
    try:
        banco_spider._BANCO = [_q("bs-s561-outra", "cdc"),
                               _q("bs-s561-cf", "cf88")]
        r = banco_spider.buscar("cf88-b", "5", 5)
        assert [q["id"] for q in r["questions"]] == ["bs-s561-cf"], r
    finally:
        banco_spider._BANCO = original


if __name__ == "__main__":
    test_item_cf88b_entregue_nos_dois_pedidos()
    test_outra_lei_segue_sem_casar()
    print("S-561 OK")
