"""S-504: arquivo de gabarito so com as letras soltas em ordem
("B C D A E", uma por linha ou separadas por virgula) devolvia {}
no extract_key, embora o arquivo ja seja identificado como
gabarito pelo nome (key_base) e a ordem seja a numeracao 1..n.
So vale o arquivo inteiro (fora o titulo GABARITO) feito de
letras maiusculas A-E/X: prosa com letra solta nao inventa
gabarito, e X (anulada) ocupa a posicao sem gravar letra."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/bancoiq-test.db")

from app.services.answer_key import extract_key

_ESPERADO = {1: "B", 2: "C", 3: "D", 4: "A", 5: "E"}


def test_letras_soltas_em_ordem():
    assert extract_key("B C D A E") == _ESPERADO
    assert extract_key("GABARITO\nB C D A E") == _ESPERADO
    assert extract_key("B\nC\nD\nA\nE\n") == _ESPERADO
    assert extract_key("B, C, D, A, E") == _ESPERADO
    assert extract_key("B;C;D;A;E") == _ESPERADO


def test_anulada_ocupa_posicao_e_prosa_nao_inventa():
    assert extract_key("B X D A E") == {1: "B", 3: "D", 4: "A", 5: "E"}
    assert extract_key("As respostas sao B C D A E do certame.") == {}
    assert extract_key("B C") == {}
    assert extract_key("b c d a e") == {}
