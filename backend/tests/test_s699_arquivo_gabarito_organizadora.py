"""S-699: arquivo "prova_gabarito_da_organizadora.pdf" nao
pareava com as questoes e o pelado
"gabarito_da_organizadora.pdf" pareava com base errada
("da_organizadora"), embora "_da_banca_examinadora" ja valesse
no nome (S-675). Idem "da_banca_organizadora"/
"da_comissao_organizadora" e o titulo na mesma linha das
letras soltas no arquivo separado. Sem gabarito/respostas no
nome ("prova_da_organizadora") continua nao pareando."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test_s699.db")

from app.services.answer_key import extract_key, key_base  # noqa: E402


def test_arquivo_gabarito_organizadora_pareia():
    assert key_base("prova_gabarito_da_organizadora.pdf") == "prova"
    assert key_base("gabarito_da_organizadora_prova.pdf") == "prova"
    assert key_base("prova_gabarito_da_banca_organizadora.pdf") == "prova"
    assert key_base("prova_gabarito_da_comissao_organizadora.pdf") == "prova"
    assert key_base("prova_gabarito_da_comissao_examinadora.pdf") == "prova"
    assert key_base("gabarito_da_organizadora.pdf") == ""
    assert key_base("prova_da_organizadora.pdf") is None


def test_titulo_organizadora_letras_soltas():
    assert extract_key("Gabarito da organizadora: B C D A E") == {
        1: "B", 2: "C", 3: "D", 4: "A", 5: "E"}
    assert extract_key(
        "Gabarito da comissão organizadora: B C D A E") == {
        1: "B", 2: "C", 3: "D", 4: "A", 5: "E"}


if __name__ == "__main__":
    test_arquivo_gabarito_organizadora_pareia()
    test_titulo_organizadora_letras_soltas()
    print("S-699 OK")
