"""S-549: pai fora da forma canonica nunca casava com a selecao.

S-537 validou o formato do parte.pai e S-236 canonizou o id da
parte, mas a comparacao do pai (S-306) so subia caixa de texto
so-letra: pai "01", "1-a" e "i-a" (formatos que a validacao
aceita) nunca batiam com a selecao "1"/"1-A"/"I-A", e a questao
valida sumia da busca do trecho certo.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services import banco_spider  # noqa: E402


def _q(parte):
    return {
        "id": "bs-s549", "lei": "cf88", "artigo": 5, "sufixo": "",
        "enunciado": "Enunciado da questao de teste?",
        "alts": {L: f"texto {L}" for L in "ABCDE"},
        "gab": "A", "comentario": "CF art. 5o.", "parte": parte,
    }


def test_pai_canonico_casa_com_selecao():
    for parte_q, parte_sel in (
        ({"kind": "alinea", "id": "a", "pai": "01"},
         {"kind": "alinea", "id": "a", "pai": "1"}),
        ({"kind": "alinea", "id": "a", "pai": "1-a"},
         {"kind": "alinea", "id": "a", "pai": "1-A"}),
        ({"kind": "alinea", "id": "a", "pai": "i-a"},
         {"kind": "alinea", "id": "a", "pai": "I-A"}),
        ({"kind": "inciso", "id": "II", "pai": "01"},
         {"kind": "inciso", "id": "II", "pai": "1"}),
        ({"kind": "inciso", "id": "II", "pai": "ÚNICO"},
         {"kind": "inciso", "id": "II", "pai": "único"}),
        ({"kind": "alinea", "id": "a", "pai": 2},
         {"kind": "alinea", "id": "a", "pai": "2"}),
    ):
        assert banco_spider._questao_valida(_q(parte_q)), parte_q
        assert banco_spider._parte_bate(parte_q, [parte_sel]), \
            (parte_q, parte_sel)


def test_pai_diferente_segue_sem_casar():
    for parte_q, parte_sel in (
        ({"kind": "alinea", "id": "a", "pai": "02"},
         {"kind": "alinea", "id": "a", "pai": "1"}),
        ({"kind": "alinea", "id": "a", "pai": "1-b"},
         {"kind": "alinea", "id": "a", "pai": "1-A"}),
        ({"kind": "alinea", "id": "a", "pai": "II"},
         {"kind": "alinea", "id": "a", "pai": "I"}),
    ):
        assert not banco_spider._parte_bate(parte_q, [parte_sel]), \
            (parte_q, parte_sel)


if __name__ == "__main__":
    test_pai_canonico_casa_com_selecao()
    test_pai_diferente_segue_sem_casar()
    print("S-549 OK")
