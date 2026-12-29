"""S-537: parte.pai fora do formato entrava como valida.

S-525 conferiu o formato do parte.id, mas o pai (inciso/
paragrafo dono da alinea, paragrafo dono do inciso, S-306)
nao era conferido: pai em lista/dict/bool, "ABC"/"IIII",
"§ 1", 0 e caput/paragrafo com pai passavam. Item assim e
ignorado, padrao S-199/S-224/S-525; os formatos que a
selecao produz (inciso romano com sufixo, paragrafo
int/"unico" com acento/"1-A") seguem validos.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services import banco_spider  # noqa: E402


def _q(parte):
    return {
        "id": "bs-s537", "lei": "cf88", "artigo": 5, "sufixo": "",
        "enunciado": "Enunciado da questao de teste?",
        "alts": {L: f"texto {L}" for L in "ABCDE"},
        "gab": "A", "comentario": "CF art. 5o.", "parte": parte,
    }


def test_parte_pai_fora_do_formato_ignorada():
    for parte in (
        {"kind": "alinea", "id": "a", "pai": ["I"]},
        {"kind": "alinea", "id": "a", "pai": {"kind": "inciso"}},
        {"kind": "alinea", "id": "a", "pai": True},
        {"kind": "alinea", "id": "a", "pai": "ABC"},
        {"kind": "alinea", "id": "a", "pai": "IIII"},
        {"kind": "alinea", "id": "a", "pai": "§ 1"},
        {"kind": "alinea", "id": "a", "pai": 0},
        {"kind": "alinea", "id": "a", "pai": ""},
        {"kind": "inciso", "id": "II", "pai": "I"},  # inciso nao mora em inciso
        {"kind": "caput", "id": None, "pai": "I"},
        {"kind": "paragrafo", "id": 2, "pai": "1"},
    ):
        assert not banco_spider._questao_valida(_q(parte)), parte


def test_parte_pai_real_segue_valida():
    for parte in (
        None,
        {"kind": "caput", "id": None},
        {"kind": "caput", "id": "caput", "pai": None},
        {"kind": "alinea", "id": "a", "pai": "II"},
        {"kind": "alinea", "id": "a", "pai": "I-A"},
        {"kind": "alinea", "id": "a", "pai": "2"},
        {"kind": "alinea", "id": "a", "pai": 2},
        {"kind": "alinea", "id": "a", "pai": "único"},
        {"kind": "inciso", "id": "II", "pai": "1-A"},
        {"kind": "inciso", "id": "II", "pai": "unico"},
        {"kind": "paragrafo", "id": 2},
    ):
        assert banco_spider._questao_valida(_q(parte)), parte


if __name__ == "__main__":
    test_parte_pai_fora_do_formato_ignorada()
    test_parte_pai_real_segue_valida()
    print("S-537 OK")
