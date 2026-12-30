"""S-626: arquivo de gabarito com titulo "Chave de respostas:",
"Gab.:" ou "Gabarito da questao:" na MESMA linha das letras
soltas em ordem devolvia {} no extract_key, embora "Gabarito:"
na mesma linha ja valesse (S-615), "chave de respostas" ja fosse
titulo/nome de arquivo (S-518), "Gab.:" ja fosse cabeca (S-481)
e "da questao" ja fosse qualificador inline (S-565). Prosa e
minuscula apos o titulo continuam sem gabarito."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test.db")

from app.services.answer_key import extract_key  # noqa: E402


def test_titulos_na_mesma_linha_das_letras():
    esperado = {1: "B", 2: "C", 3: "D", 4: "A", 5: "E"}
    for texto in ("Chave de respostas: B C D A E",
                  "Chave de resposta: B C D A E",
                  "Gab.: B C D A E",
                  "Gab: B C D A E",
                  "Gabarito da questão: B C D A E"):
        assert extract_key(texto) == esperado, texto


def test_prosa_e_minuscula_nao_inventam_gabarito():
    assert extract_key("Chave de respostas: a lei preve o prazo") == {}
    assert extract_key("Gab.: b c d a e") == {}


if __name__ == "__main__":
    test_titulos_na_mesma_linha_das_letras()
    test_prosa_e_minuscula_nao_inventam_gabarito()
    print("S-626 OK")
