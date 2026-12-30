"""S-640: arquivo de gabarito so de letras soltas separadas por
travessao ("B-C-D-A-E" com en/em dash, copia de PDF) devolvia {}
e nenhum gabarito era aplicado, embora hifen/ponto (S-601) e
virgula/barra ja separassem a sequencia. Maiuscula e arquivo
inteiro seguem exigidos: prosa nao inventa gabarito."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.answer_key import extract_key  # noqa: E402


def test_letras_soltas_separadas_por_travessao():
    esperado = {1: "B", 2: "C", 3: "D", 4: "A", 5: "E"}
    assert extract_key("B–C–D–A–E") == esperado
    assert extract_key("B—C—D—A—E") == esperado
    # anulada (X) ocupa a posicao, sem gabarito
    assert extract_key("B–X–D–A–E") == {1: "B", 3: "D", 4: "A", 5: "E"}


def test_prosa_e_minuscula_nao_inventam():
    assert extract_key("B–C–D texto qualquer aqui") == {}
    assert extract_key("b–c–d–a–e") == {}


if __name__ == "__main__":
    test_letras_soltas_separadas_por_travessao()
    test_prosa_e_minuscula_nao_inventam()
    print("S-640 OK")
