"""S-761: selecao plural do banco do Spider ("5 incisos",
"5 paragrafos") so entregava questao etiquetada no proprio
inciso/paragrafo: a alinea do inciso (pai romano) e o inciso/
alinea do paragrafo (pai/par numerico) sao filhos do trecho
selecionado -- como o extract_selected ja inclui os filhos
(S-255) -- mas ficavam fora e disponiveis vinha subcontado.
Sem pai/par na etiqueta segue fail-closed (indistinguivel)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test-s761.db")

from app.services import banco_spider  # noqa: E402

_ALTS = {"A": "opcao um distinta", "B": "opcao dois distinta",
         "C": "opcao tres distinta", "D": "opcao quatro distinta",
         "E": "opcao cinco distinta"}


def _item(id_, parte):
    return {"id": id_, "lei": "cf88", "artigo": 5,
            "enunciado": "Assinale a correta sobre a igualdade.",
            "alts": dict(_ALTS), "gab": "A",
            "comentario": "O caput garante a igualdade.",
            "parte": parte}


_BANCO = [
    _item("inc", {"kind": "inciso", "id": "I"}),
    _item("al-inc", {"kind": "alinea", "id": "a", "pai": "I"}),
    _item("par", {"kind": "paragrafo", "id": 1}),
    _item("inc-par", {"kind": "inciso", "id": "II", "pai": "1"}),
    _item("al-par", {"kind": "alinea", "id": "b", "pai": "II",
                     "par": "1"}),
    _item("al-direta-par", {"kind": "alinea", "id": "c", "pai": "2"}),
    _item("al-sem-pai", {"kind": "alinea", "id": "d"}),
    _item("caput", {"kind": "caput", "id": None}),
]


def _ids(selecao):
    banco_spider._BANCO = list(_BANCO)
    try:
        r = banco_spider.buscar("cf88", selecao, 20)
        return r["disponiveis"], {q["id"] for q in r["questions"]}
    finally:
        banco_spider._BANCO = None


def test_incisos_inclui_alinea_do_inciso():
    disponiveis, ids = _ids("5 incisos")
    assert ids == {"inc", "al-inc", "inc-par", "al-par"}, ids
    assert disponiveis == 4


def test_paragrafos_inclui_filhos_do_paragrafo():
    disponiveis, ids = _ids("5 paragrafos")
    assert ids == {"par", "inc-par", "al-par", "al-direta-par"}, ids
    assert disponiveis == 4


def test_sem_pai_e_caput_seguem_fora_do_plural():
    for selecao in ("5 incisos", "5 paragrafos"):
        _, ids = _ids(selecao)
        assert "al-sem-pai" not in ids, (selecao, ids)
        assert "caput" not in ids, (selecao, ids)
