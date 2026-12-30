"""S-711: arquivo "prova_gabarito_divulgado.pdf" nao pareava
com as questoes e o pelado "gabarito_divulgado.pdf" pareava
com base errada ("divulgado"), embora os demais qualificadores
("_oficial", "_provisorio"...) ja valessem no nome. Idem o
titulo na mesma linha das letras soltas no arquivo separado.
Sem gabarito/respostas no nome ("prova_divulgado") continua
nao pareando."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test_s698.db")

from app.services.answer_key import extract_key, key_base  # noqa: E402


def test_arquivo_gabarito_divulgado_pareia():
    assert key_base("prova_gabarito_divulgado.pdf") == "prova"
    assert key_base("gabarito_divulgado_prova.pdf") == "prova"
    assert key_base("prova_respostas_divulgadas.pdf") == "prova"
    assert key_base("gabarito_divulgado.pdf") == ""
    assert key_base("prova_divulgado.pdf") is None


def test_titulo_divulgado_letras_soltas():
    assert extract_key("Gabarito divulgado: B C D A E") == {
        1: "B", 2: "C", 3: "D", 4: "A", 5: "E"}
    assert extract_key(
        "Gabarito divulgado pela banca: B C D A E") == {
        1: "B", 2: "C", 3: "D", 4: "A", 5: "E"}


if __name__ == "__main__":
    test_arquivo_gabarito_divulgado_pareia()
    test_titulo_divulgado_letras_soltas()
    print("S-711 OK")
