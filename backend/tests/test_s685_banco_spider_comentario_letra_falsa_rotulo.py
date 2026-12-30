"""S-685: comentario "A e falsa"/"Certa: D" quebrava no balanceamento.

_CITA_LETRA_RE (S-575/S-599/S-611/S-623/S-635/S-648/S-660)
pegava "A esta errada"/"Erradas: A e C"/"D e a alternativa
correta", mas nao as formas com falsa/verdadeira ("A e falsa",
"A e C sao falsas", "D e a verdadeira", "Falsas: A e C") nem o
rotulo singular com dois-pontos ("Errada: A", "Certa: D",
"Alternativa: D", "Letra: D"): buscar() embaralhava as letras
e o comentario passava a apontar para outras alternativas.
Prosa sem letra ("A igualdade e verdadeira...", "A certa e a
igualdade...", "Falsa e a alegacao...") segue balanceada.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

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
            "A é falsa, conforme o trecho selecionado.",
            "A e C são falsas, conforme o trecho selecionado.",
            "D é a verdadeira, conforme o trecho selecionado.",
            "Falsas: A e C, conforme o trecho selecionado.",
            "Errada: A, conforme o trecho selecionado.",
            "Certa: D, conforme o trecho selecionado.",
            "Alternativa: D, conforme o trecho selecionado.",
            "Letra: D, conforme o trecho selecionado."):
        entregue = _buscar(_q("bs-s684-letra", comentario))
        assert entregue["answer"] == "D", entregue
        assert entregue["options"]["D"].startswith("texto D"), entregue
        assert entregue["explanation"] == comentario, entregue


def test_prosa_sem_letra_segue_balanceada():
    for comentario in (
            "A igualdade é verdadeira, conforme o trecho.",
            "A certa é a igualdade perante a lei, conforme o trecho.",
            "Falsa é a alegação contrária ao trecho selecionado."):
        entregue = _buscar(_q("bs-s684-sem-letra", comentario))
        assert entregue["answer"] == "A", entregue
        assert entregue["options"]["A"].startswith("texto D"), entregue


if __name__ == "__main__":
    test_comentario_citando_letra_preserva_ordem_original()
    test_prosa_sem_letra_segue_balanceada()
    print("S-685 OK")
