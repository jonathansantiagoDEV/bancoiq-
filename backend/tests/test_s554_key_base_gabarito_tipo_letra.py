"""S-554: arquivo de gabarito com tipo em LETRA no nome
("prova_gabarito_tipo_a.pdf", "prova_gabarito_tipo_b.pdf" -- tipo
A/B/C e comum em prova de banca) nao pareava com a prova: era
lido como arquivo de questoes e o gabarito nunca era aplicado,
embora "tipo_1"/"tipo1" ja valessem (S-375). Sem gabarito no nome
("prova_tipo_a") continua nao sendo arquivo de gabarito."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test_s554.db")

from app.services.answer_key import key_base  # noqa: E402


def test_gabarito_tipo_letra_pareia_com_a_prova():
    assert key_base("prova_gabarito_tipo_a.pdf") == "prova"
    assert key_base("prova_gabarito_tipo_b.pdf") == "prova"
    assert key_base("prova - gabarito tipo C.pdf") == "prova"
    assert key_base("gabarito_tipo_a_prova.pdf") == "prova"
    assert key_base("prova_gabarito_oficial_tipo_a.pdf") == "prova"
    assert key_base("prova_respostas_tipo_b.pdf") == "prova"


def test_gabarito_tipo_letra_pelado_sem_base():
    assert key_base("gabarito_tipo_a.pdf") == ""
    assert key_base("gabarito_tipo_b.pdf") == ""


def test_tipo_letra_sem_gabarito_nao_e_arquivo_de_gabarito():
    assert key_base("prova_tipo_a.pdf") is None
    assert key_base("prova_tipo_b.pdf") is None


if __name__ == "__main__":
    test_gabarito_tipo_letra_pareia_com_a_prova()
    test_gabarito_tipo_letra_pelado_sem_base()
    test_tipo_letra_sem_gabarito_nao_e_arquivo_de_gabarito()
    print("S-554 OK")
