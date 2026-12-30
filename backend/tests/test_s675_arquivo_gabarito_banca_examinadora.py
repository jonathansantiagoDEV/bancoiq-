"""S-675: arquivo "prova_gabarito_da_banca_examinadora.pdf" nao
pareava com as questoes e o pelado
"gabarito_da_banca_examinadora.pdf" pareava com base errada
("examinadora"), embora "_da_banca" ja valesse no nome (S-603).
Idem o titulo na mesma linha das letras soltas no arquivo
separado. Sem gabarito/respostas no nome
("prova_da_banca_examinadora") continua nao pareando."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

from app.services.answer_key import extract_key, key_base  # noqa: E402


def test_arquivo_gabarito_banca_examinadora_pareia():
    assert key_base("prova_gabarito_da_banca_examinadora.pdf") == "prova"
    assert key_base("gabarito_da_banca_examinadora_prova.pdf") == "prova"
    assert key_base("gabarito_da_banca_examinadora.pdf") == ""
    assert key_base("prova_da_banca_examinadora.pdf") is None


def test_titulo_banca_examinadora_letras_soltas():
    assert extract_key(
        "Gabarito da banca examinadora: B C D A E") == {
        1: "B", 2: "C", 3: "D", 4: "A", 5: "E"}


if __name__ == "__main__":
    test_arquivo_gabarito_banca_examinadora_pareia()
    test_titulo_banca_examinadora_letras_soltas()
    print("S-675 OK")
