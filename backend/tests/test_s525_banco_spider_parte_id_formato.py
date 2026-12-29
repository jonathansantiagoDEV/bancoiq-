"""S-525: parte.id fora do formato do kind entrava como valida.

_questao_valida conferia tipo/presenca da etiqueta de parte, mas
nao o formato: inciso "ABC"/5/IIII, alinea "12"/"ab", paragrafo
"abc"/"0-A" e caput com id 123 passavam e saiam rotulados
"art. 5o, ABC", "alinea 12", "§ abcº" na selecao do artigo
inteiro. Item assim e ignorado, padrao S-199/S-224/S-227; os
formatos reais do banco (caput id "caput", paragrafo int/"unico"
com acento/"1-A", inciso romano com sufixo) seguem validos.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services import banco_spider  # noqa: E402


def _q(parte):
    return {
        "id": "bs-s525", "lei": "cf88", "artigo": 5, "sufixo": "",
        "enunciado": "Enunciado da questao de teste?",
        "alts": {L: f"texto {L}" for L in "ABCDE"},
        "gab": "A", "comentario": "CF art. 5o.", "parte": parte,
    }


def test_parte_id_fora_do_formato_ignorada():
    for parte in (
        {"kind": "inciso", "id": "ABC"},
        {"kind": "inciso", "id": "IIII"},
        {"kind": "inciso", "id": 5},
        {"kind": "alinea", "id": "12"},
        {"kind": "alinea", "id": "ab"},
        {"kind": "paragrafo", "id": "abc"},
        {"kind": "paragrafo", "id": "0-A"},
        {"kind": "paragrafo", "id": "0"},
        {"kind": "caput", "id": 123},
        {"kind": "caput", "id": "xyz"},
    ):
        assert not banco_spider._questao_valida(_q(parte)), parte


def test_parte_id_real_segue_valida():
    for parte in (
        None,
        {"kind": "caput", "id": None},
        {"kind": "caput", "id": "caput"},
        {"kind": "inciso", "id": "IX"},
        {"kind": "inciso", "id": "I-A"},
        {"kind": "alinea", "id": "b"},
        {"kind": "paragrafo", "id": 2},
        {"kind": "paragrafo", "id": "2"},
        {"kind": "paragrafo", "id": "1-A"},
        {"kind": "paragrafo", "id": "único"},
        {"kind": "paragrafo", "id": "unico"},
    ):
        assert banco_spider._questao_valida(_q(parte)), parte


if __name__ == "__main__":
    test_parte_id_fora_do_formato_ignorada()
    test_parte_id_real_segue_valida()
    print("S-525 OK")
