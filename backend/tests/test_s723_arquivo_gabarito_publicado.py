"""S-723: arquivo "prova_gabarito_publicado.pdf" nao pareava
com as questoes e o pelado "gabarito_publicado.pdf" pareava
com base errada ("publicado"), embora o sinonimo
"_divulgado" ja valesse no nome (S-711). Idem o titulo na
mesma linha das letras soltas no arquivo separado. Sem
gabarito/respostas no nome ("prova_publicado") continua nao
pareando."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

from app.services.answer_key import extract_key, key_base  # noqa: E402


def test_arquivo_gabarito_publicado_pareia():
    assert key_base("prova_gabarito_publicado.pdf") == "prova"
    assert key_base("gabarito_publicado_prova.pdf") == "prova"
    assert key_base("prova_respostas_publicadas.pdf") == "prova"
    assert key_base("gabarito_publicado.pdf") == ""
    assert key_base("prova_publicado.pdf") is None


def test_titulo_publicado_letras_soltas():
    assert extract_key("Gabarito publicado: B C D A E") == {
        1: "B", 2: "C", 3: "D", 4: "A", 5: "E"}
    assert extract_key(
        "Gabarito publicado pela banca: B C D A E") == {
        1: "B", 2: "C", 3: "D", 4: "A", 5: "E"}


if __name__ == "__main__":
    test_arquivo_gabarito_publicado_pareia()
    test_titulo_publicado_letras_soltas()
    print("S-723 OK")
