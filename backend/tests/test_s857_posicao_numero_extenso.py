"""S-857: posicao citada com numero por extenso ("a opcao
numero quatro", "o item numero quatro", "alternativa de
numero quatro") nao era detectada no banco do Spider: o
balanceamento trocava as letras e o comentario passava a
apontar para outra alternativa. A posicao ordinal ("quarta
alternativa", S-749) e a numerica ("alternativa 4", S-785)
ja eram lidas. Numero de outra coisa ("numero quatro do
artigo") segue prosa balanceada.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/bancoiq-test.db")

from app.services import banco_spider  # noqa: E402

_OPTS = {"A": "opcao um distinta", "B": "opcao dois distinta",
         "C": "opcao tres distinta", "D": "opcao quatro distinta",
         "E": "opcao cinco distinta"}

_CITAM = (
    "A opcao numero quatro reproduz o caput do artigo citado.",
    "O item numero quatro reproduz o caput do artigo citado.",
    "A alternativa de numero quatro reproduz o caput citado.",
    "A assertiva numero um reproduz o caput do artigo citado.",
)

_PROSA = (
    "O numero quatro do artigo trata da igualdade de todos.",
    "A quarta hipotese do artigo trata da igualdade de todos.",
    "O caput garante a igualdade de todos perante a lei.",
)


def _buscar(comentario):
    banco_spider._BANCO = [{
        "id": "t-s857", "lei": "cf88", "artigo": 5,
        "enunciado": "Assinale a correta sobre a igualdade.",
        "alts": dict(_OPTS), "gab": "D", "comentario": comentario,
    }]
    try:
        return banco_spider.buscar("cf88", "5", 1)["questions"][0]
    finally:
        banco_spider._BANCO = None


def test_comentario_posicao_numero_extenso_mantem_ordem():
    for comentario in _CITAM:
        q = _buscar(comentario)
        assert q["answer"] == "D", (comentario, q)
        assert q["options"] == _OPTS, (comentario, q)


def test_prosa_do_banco_segue_balanceada():
    for comentario in _PROSA:
        q = _buscar(comentario)
        assert q["options"][q["answer"]] == _OPTS["D"], q
        assert set(q["options"].values()) == set(_OPTS.values()), q
