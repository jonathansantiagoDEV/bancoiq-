"""S-687: arquivo "prova_gabarito_provisorio.pdf" nao pareava
com as questoes e o pelado "gabarito_provisorio.pdf" pareava
com base errada ("provisorio"), embora "_preliminar" ja
valesse no nome e "provisório" seja o mesmo qualificador.
Idem o titulo na mesma linha das letras soltas no arquivo
separado. Sem gabarito/respostas no nome
("prova_provisorio") continua nao pareando."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/bancoiq-test.db")

from app.services.answer_key import extract_key, key_base  # noqa: E402


def test_arquivo_gabarito_provisorio_pareia():
    assert key_base("prova_gabarito_provisorio.pdf") == "prova"
    assert key_base("gabarito_provisorio_prova.pdf") == "prova"
    assert key_base("prova_respostas_provisorias.pdf") == "prova"
    assert key_base("gabarito_provisorio.pdf") == ""
    assert key_base("prova_provisorio.pdf") is None


def test_titulo_provisorio_letras_soltas():
    assert extract_key("Gabarito provisório: B C D A E") == {
        1: "B", 2: "C", 3: "D", 4: "A", 5: "E"}


if __name__ == "__main__":
    test_arquivo_gabarito_provisorio_pareia()
    test_titulo_provisorio_letras_soltas()
    print("S-687 OK")
