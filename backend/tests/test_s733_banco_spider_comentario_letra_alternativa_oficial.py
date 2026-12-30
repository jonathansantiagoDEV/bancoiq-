"""S-733: comentario "Alternativa oficial: D" quebrava a ordem.

_CITA_LETRA_RE (S-575/S-599/S-648/S-709/S-721) pegava
"Alternativa D", "Alternativa: D" e "Gabarito oficial: D", mas
nao o qualificador apos os outros substantivos de rotulo
("Alternativa oficial: D", "Letra oficial: D", "Opcao oficial:
D", "Item oficial: D", "Alternativa definitiva e D", "Letra
final e a D"): buscar() embaralhava as letras e o comentario
passava a apontar para outra alternativa. Prosa sem letra
("Alternativa oficial: a igualdade...", "Letra oficial sera
divulgada...") segue balanceada.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test_s733.db")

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
            "Alternativa oficial: D, conforme o trecho selecionado.",
            "Letra oficial: D, conforme o trecho selecionado.",
            "Opção oficial: D, conforme o trecho selecionado.",
            "Item oficial: D, conforme o trecho selecionado.",
            "Alternativa definitiva é D, conforme o trecho selecionado.",
            "Letra final é a D, conforme o trecho selecionado."):
        entregue = _buscar(_q("bs-s733-letra", comentario))
        assert entregue["answer"] == "D", entregue
        assert entregue["options"]["D"].startswith("texto D"), entregue
        assert entregue["explanation"] == comentario, entregue


def test_prosa_sem_letra_segue_balanceada():
    for comentario in (
            "Alternativa oficial: a igualdade perante a lei, no trecho.",
            "Letra oficial será divulgada pela banca após o certame.",
            "Alternativa definitiva é a igualdade perante a lei."):
        entregue = _buscar(_q("bs-s733-sem-letra", comentario))
        assert entregue["answer"] == "A", entregue
        assert entregue["options"]["A"].startswith("texto D"), entregue


if __name__ == "__main__":
    test_comentario_citando_letra_preserva_ordem_original()
    test_prosa_sem_letra_segue_balanceada()
    print("S-733 OK")
