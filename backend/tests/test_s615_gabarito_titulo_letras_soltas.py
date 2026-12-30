"""S-615: arquivo de gabarito com o titulo na MESMA linha das
letras soltas em ordem ("Gabarito: B C D A E", "Respostas:
B, C, D, A, E", "Gabarito oficial: B C D A E") devolvia {} no
extract_key, embora o titulo na linha anterior e as letras
soltas ja valessem (S-504) -- o titulo grudado derrubava a
sequencia inteira. A ordem e a numeracao 1..n e a anulada
ocupa a posicao; prosa apos o titulo e minuscula continuam
sem gabarito (nunca inventar)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.answer_key import extract_key  # noqa: E402


def test_titulo_na_mesma_linha_das_letras():
    esperado = {1: "B", 2: "C", 3: "D", 4: "A", 5: "E"}
    for texto in ("Gabarito: B C D A E",
                  "Respostas: B, C, D, A, E",
                  "Gabarito oficial: B C D A E",
                  "Gabarito atualizado: B C D A E"):
        assert extract_key(texto) == esperado, texto


def test_anulada_ocupa_posicao_e_certo_errado():
    assert extract_key("Gabarito: B ANULADA D A E") == \
        {1: "B", 3: "D", 4: "A", 5: "E"}
    assert extract_key("Respostas: CERTO ERRADO CERTO") == \
        {1: "CERTO", 2: "ERRADO", 3: "CERTO"}


def test_prosa_e_minuscula_nao_inventam_gabarito():
    assert extract_key("Gabarito: a lei preve o prazo do tema") == {}
    assert extract_key("Gabarito: b c d a e") == {}
    assert extract_key("Gabarito: B C texto qualquer D E") == {}


if __name__ == "__main__":
    test_titulo_na_mesma_linha_das_letras()
    test_anulada_ocupa_posicao_e_certo_errado()
    test_prosa_e_minuscula_nao_inventam_gabarito()
    print("S-615 OK")
