"""S-601: arquivo de gabarito so com as letras soltas em ordem
separadas por hifen/ponto ("B-C-D-A-E", "B.C.D.A.E",
"B-C-ANULADA-D-E") devolvia {} no extract_key, embora espaco,
virgula, ponto-e-virgula e barra ja separassem a mesma
sequencia (S-504/S-566). A ordem e a numeracao 1..n e a
anulada ocupa a posicao; maiuscula e arquivo inteiro seguem
exigidos -- prosa e minuscula continuam sem gabarito."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.answer_key import extract_key  # noqa: E402

_ESPERADO = {1: "B", 2: "C", 3: "D", 4: "A", 5: "E"}


def test_letras_soltas_com_hifen_e_ponto():
    assert extract_key("B-C-D-A-E") == _ESPERADO
    assert extract_key("B.C.D.A.E") == _ESPERADO
    assert extract_key("GABARITO\nB-C-D") == {1: "B", 2: "C", 3: "D"}
    assert extract_key("B - C - D") == {1: "B", 2: "C", 3: "D"}


def test_anulada_na_sequencia_com_hifen():
    assert extract_key("B-C-ANULADA-D-E") == \
        {1: "B", 2: "C", 4: "D", 5: "E"}


def test_prosa_e_minuscula_nao_inventam():
    assert extract_key("As respostas sao B-C-D-A-E do certame.") == {}
    assert extract_key("b-c-d-a-e") == {}
    assert extract_key("B-C") == {}


if __name__ == "__main__":
    test_letras_soltas_com_hifen_e_ponto()
    test_anulada_na_sequencia_com_hifen()
    test_prosa_e_minuscula_nao_inventam()
    print("S-601 OK")
