"""S-797: letra da alternativa entre parenteses/colchetes/aspas
("a alternativa (D) reproduz o caput", "gabarito: (D)",
"a alternativa 'D'...") tambem cita a letra: o embaralhamento
troca as letras e a explicacao/comentario passa a apontar para
outra. So a letra pelada era detectada, nas geradas e no banco
do Spider. Prosa com parenteses sem letra segue valendo.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/bancoiq-test.db")

from app.services import banco_spider  # noqa: E402
from app.services.questoes_geradas import _explicacao_coerente  # noqa: E402

_OPTS = {"A": "opcao um distinta", "B": "opcao dois distinta",
         "C": "opcao tres distinta", "D": "opcao quatro distinta",
         "E": "opcao cinco distinta"}

_CITAM = (
    "A alternativa (D) reproduz o caput do artigo citado.",
    "A alternativa 'D' reproduz o caput do artigo citado.",
    'A alternativa "D" reproduz o caput do artigo citado.',
    "A opcao [D] reproduz o caput do artigo citado.",
    "A letra (D) reproduz o caput do artigo citado.",
    "O item (B) erra ao afirmar o contrario do caput.",
    "Gabarito: (D). O caput garante a igualdade perante a lei.",
    "Correta: (D). O caput garante a igualdade perante a lei.",
    "Alternativa certa: (D), conforme o caput do artigo.",
    "A resposta e a (D), conforme o caput do artigo citado.",
)


def test_explicacao_gerada_citando_letra_entre_pontuacao_rejeitada():
    for explicacao in _CITAM:
        assert not _explicacao_coerente(explicacao, _OPTS, "D"), explicacao
    # controles: prosa com parenteses/aspas sem letra de alternativa
    for explicacao in (
            "A alternativa (correta) reproduz o caput do artigo.",
            "A alternativa 'correta' reproduz o caput do artigo.",
            "O item (I) do artigo trata da igualdade perante a lei.",
            "O caput garante a igualdade de todos perante a lei."):
        assert _explicacao_coerente(explicacao, _OPTS, "D"), explicacao


def _buscar(comentario):
    banco_spider._BANCO = [{
        "id": "t-s797", "lei": "cf88", "artigo": 5,
        "enunciado": "Assinale a correta sobre a igualdade.",
        "alts": dict(_OPTS), "gab": "D", "comentario": comentario,
    }]
    try:
        return banco_spider.buscar("cf88", "5", 1)["questions"][0]
    finally:
        banco_spider._BANCO = None


def test_comentario_do_banco_citando_letra_entre_pontuacao_mantem_ordem():
    for comentario in _CITAM:
        q = _buscar(comentario)
        assert q["answer"] == "D", (comentario, q)
        assert q["options"] == _OPTS, (comentario, q)


def test_prosa_do_banco_segue_balanceada():
    q = _buscar("O caput (art. 5) garante a igualdade perante a lei.")
    assert q["options"][q["answer"]] == _OPTS["D"], q
    assert set(q["options"].values()) == set(_OPTS.values()), q
