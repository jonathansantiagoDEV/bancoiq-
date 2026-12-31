"""S-821: letra citada pelo verbo de marcar ("Assinale a D",
"Marque a D", "Escolha a D", "a ser assinalada e a D") nao era
detectada: o balanceamento trocava as letras e o comentario/
explicacao passava a apontar para outra alternativa. As
formas com rotulo ("alternativa D", "gabarito: D") ja eram
lidas. Prosa com o mesmo verbo ("Assinale a alternativa
correta...", "Escolha a igualdade...") segue valendo.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services import banco_spider  # noqa: E402
from app.services.questoes_geradas import _explicacao_coerente  # noqa: E402

_OPTS = {"A": "opcao um distinta", "B": "opcao dois distinta",
         "C": "opcao tres distinta", "D": "opcao quatro distinta",
         "E": "opcao cinco distinta"}

_CITAM = (
    "Assinale a D, pois reproduz o caput do artigo citado.",
    "Marque a D: e a que reproduz o caput do artigo.",
    "Escolha a D, conforme o caput do artigo citado.",
    "Opte pela D, que reproduz o caput do artigo citado.",
    "A alternativa a ser assinalada e a D, pelo caput.",
    "Deve ser assinalada a D, conforme o caput citado.",
)

_PROSA = (
    "Assinale a alternativa correta sobre a igualdade perante a lei.",
    "Escolha a igualdade como fundamento do caput do artigo.",
    "Marque o prazo de trinta dias previsto no caput do artigo.",
    "O caput garante a igualdade de todos perante a lei.",
)


def test_explicacao_gerada_assinalar_letra_rejeitada():
    for explicacao in _CITAM:
        assert not _explicacao_coerente(explicacao, _OPTS, "D"), explicacao
    for explicacao in _PROSA:
        assert _explicacao_coerente(explicacao, _OPTS, "D"), explicacao


def _buscar(comentario):
    banco_spider._BANCO = [{
        "id": "t-s821", "lei": "cf88", "artigo": 5,
        "enunciado": "Assinale a correta sobre a igualdade.",
        "alts": dict(_OPTS), "gab": "D", "comentario": comentario,
    }]
    try:
        return banco_spider.buscar("cf88", "5", 1)["questions"][0]
    finally:
        banco_spider._BANCO = None


def test_comentario_do_banco_assinalar_letra_mantem_ordem():
    for comentario in _CITAM:
        q = _buscar(comentario)
        assert q["answer"] == "D", (comentario, q)
        assert q["options"] == _OPTS, (comentario, q)


def test_prosa_do_banco_segue_balanceada():
    q = _buscar(_PROSA[0])
    assert q["options"][q["answer"]] == _OPTS["D"], q
    assert set(q["options"].values()) == set(_OPTS.values()), q
