"""S-566: arquivo de gabarito so com as letras soltas em ordem
e a anulada por extenso ("B C ANULADA D E", uma por linha ou
por virgula) devolvia {} no extract_key, embora o X na mesma
sequencia ja ocupasse a posicao (S-504) e ANULADA/NULA por
extenso ja valessem na tabela em colunas (S-441). A anulada
ocupa a posicao e fica sem gabarito (Curadoria), sem deslocar
as letras seguintes; prosa continua nao inventando gabarito."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.answer_key import extract_key  # noqa: E402

_ESPERADO = {1: "B", 2: "C", 4: "D", 5: "E"}


def test_anulada_por_extenso_ocupa_a_posicao():
    assert extract_key("B C ANULADA D E") == _ESPERADO
    assert extract_key("B\nC\nANULADA\nD\nE") == _ESPERADO
    assert extract_key("B, C, ANULADA, D, E") == _ESPERADO
    assert extract_key("GABARITO\nB C NULA D E") == _ESPERADO


def test_prosa_e_minuscula_nao_inventam():
    assert extract_key("As respostas sao B C ANULADA D E do certame.") == {}
    assert extract_key("b c anulada d e") == {}


if __name__ == "__main__":
    test_anulada_por_extenso_ocupa_a_posicao()
    test_prosa_e_minuscula_nao_inventam()
    print("S-566 OK")
