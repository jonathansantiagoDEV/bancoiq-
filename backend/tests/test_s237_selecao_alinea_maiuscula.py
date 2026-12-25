"""S-237: alinea digitada em maiuscula ("5 A", "5 alinea B") era
descartada em silencio pelo _parse_selection e a selecao virava o
artigo inteiro: buscar() entregava questao de qualquer trecho e a
geracao por IA lia o artigo todo, quebrando a condizencia. O mesmo
com a palavra "inciso" seguida de romano minusculo de uma letra
("5 inciso i" virava alinea i). Letra maiuscula fora dos romanos
I/V/X/L/C e alinea; apos "alinea"/"inciso" a letra seguinte vale
naquele tipo, em qualquer caixa."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.questoes_geradas import _parse_selection, _label  # noqa: E402


def _partes(sel):
    keys = _parse_selection(sel)
    assert len(keys) == 1
    return keys[0]["partes"]


def test_alinea_maiuscula_nao_vira_artigo_inteiro():
    assert _partes("5 A") == [{"kind": "alinea", "id": "a", "pai": None}]
    assert _partes("5 alinea B") == [{"kind": "alinea", "id": "b", "pai": None}]
    assert _partes("5 alínea B") == [{"kind": "alinea", "id": "b", "pai": None}]
    assert _label(_parse_selection("5 A")[0]) == "art. 5º, alínea a"


def test_palavra_inciso_alinea_desambigua_letra_unica():
    assert _partes("5 inciso i") == [{"kind": "inciso", "id": "I", "pai": None}]
    assert _partes("5 alinea i") == [{"kind": "alinea", "id": "i", "pai": None}]


def test_formas_que_ja_funcionavam_seguem_iguais():
    assert _partes("5 a") == [{"kind": "alinea", "id": "a", "pai": None}]
    assert _partes("5 I") == [{"kind": "inciso", "id": "I", "pai": None}]
    assert _partes("5 XXIII") == [{"kind": "inciso", "id": "XXIII", "pai": None}]
    assert _partes("5 caput") == [{"kind": "caput", "id": None, "pai": None}]
    assert _parse_selection("103-A")[0]["suffix"] == "A"
