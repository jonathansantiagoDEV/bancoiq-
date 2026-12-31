"""S-845: letra citada no passado como escolhida ("D foi
a escolhida", "A escolhida foi a D", "A escolha foi a D",
"O gabarito foi a D") nao era detectada no banco do
Spider: o balanceamento trocava as letras e o comentario
passava a apontar para outra alternativa. O presente
("D e a escolhida", S-833) ja era lido. Prosa com o mesmo
verbo ("A escolhida foi a igualdade...") segue balanceada.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services import banco_spider  # noqa: E402

_OPTS = {"A": "opcao um distinta", "B": "opcao dois distinta",
         "C": "opcao tres distinta", "D": "opcao quatro distinta",
         "E": "opcao cinco distinta"}

_CITAM = (
    "D foi a escolhida, pois reproduz o caput do artigo citado.",
    "A escolhida foi a D, conforme o caput do artigo citado.",
    "D foi escolhida, pois reproduz o caput do artigo citado.",
    "A escolha foi a D, conforme o caput do artigo citado.",
    "O gabarito foi a D, conforme o caput do artigo citado.",
    "A resposta foi a D, conforme o caput do artigo citado.",
)

_PROSA = (
    "A escolhida foi a igualdade como fundamento do caput.",
    "A escolha foi pelo prazo previsto no caput do artigo.",
    "O caput garante a igualdade de todos perante a lei.",
)


def _buscar(comentario):
    banco_spider._BANCO = [{
        "id": "t-s845", "lei": "cf88", "artigo": 5,
        "enunciado": "Assinale a correta sobre a igualdade.",
        "alts": dict(_OPTS), "gab": "D", "comentario": comentario,
    }]
    try:
        return banco_spider.buscar("cf88", "5", 1)["questions"][0]
    finally:
        banco_spider._BANCO = None


def test_comentario_do_banco_letra_foi_escolhida_mantem_ordem():
    for comentario in _CITAM:
        q = _buscar(comentario)
        assert q["answer"] == "D", (comentario, q)
        assert q["options"] == _OPTS, (comentario, q)


def test_prosa_do_banco_segue_balanceada():
    for comentario in _PROSA:
        q = _buscar(comentario)
        assert q["options"][q["answer"]] == _OPTS["D"], q
        assert set(q["options"].values()) == set(_OPTS.values()), q
