"""S-575: comentario citando a letra quebrava apos o balanceamento.

buscar() embaralha as alternativas (_balancear forca o gabarito
na letra da posicao), mas o comentario do banco cita a letra
original em parte do acervo ("Correta a D: ...", "a alternativa
B erra..."): entregue na primeira posicao, o gabarito virava A
e o comentario seguia dizendo D -- gabarito comentado apontando
para outra alternativa. Questao cujo comentario cita letra sai
com as alternativas na ordem original; as demais seguem
balanceadas como antes.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-s575.db")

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
            "Correta a D: CF, art. 5o, caput, texto do trecho.",
            "CF, art. 5o, caput. A alternativa B erra o trecho.",
            "CF, art. 5o, caput. O gabarito e a letra D do trecho."):
        entregue = _buscar(_q("bs-s575-letra", comentario))
        assert entregue["answer"] == "D", entregue
        assert entregue["options"]["D"].startswith("texto D"), entregue
        assert entregue["explanation"] == comentario, entregue


def test_sem_citar_letra_segue_balanceada():
    entregue = _buscar(_q(
        "bs-s575-sem-letra",
        "CF, art. 5o, caput: todos sao iguais perante a lei."))
    # primeira posicao: balanceamento poe o gabarito em A, com o
    # texto certo acompanhando a letra nova
    assert entregue["answer"] == "A", entregue
    assert entregue["options"]["A"].startswith("texto D"), entregue


if __name__ == "__main__":
    test_comentario_citando_letra_preserva_ordem_original()
    test_sem_citar_letra_segue_balanceada()
    print("S-575 OK")
