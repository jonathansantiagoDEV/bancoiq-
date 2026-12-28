"""S-375: "prova_gabarito_tipo1.pdf" / "prova_gabarito_tipo_1.pdf"
nao pareavam com "prova.pdf" (key_base=None): o qualificador de
tipo da prova nao era removido e o arquivo de gabarito era lido
como arquivo de questoes. Sem gabarito/respostas no nome, continua
nao sendo arquivo de gabarito ("prova_tipo1" nao pareia)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.answer_key import base_name, key_base


def test_gabarito_tipo_pareia_com_a_prova():
    assert key_base("prova_gabarito_tipo1.pdf") == "prova"
    assert key_base("prova_gabarito_tipo_1.pdf") == "prova"
    assert key_base("prova_gabarito_tipo_1.pdf") == \
        base_name("prova.pdf")
    assert key_base("prova - gabarito tipo 2.pdf") == "prova"
    assert key_base("gabarito_tipo_1_prova.pdf") == "prova"
    assert key_base("prova_gabarito_oficial_tipo_2.pdf") == "prova"
    assert key_base("prova_respostas_tipo3.pdf") == "prova"


def test_gabarito_tipo_pelado_sem_base():
    # S-268: sem nome da prova, base "" (nao pareia com "tipo1")
    assert key_base("gabarito_tipo1.pdf") == ""
    assert key_base("gabarito_tipo_1.pdf") == ""


def test_tipo_sem_gabarito_nao_e_arquivo_de_gabarito():
    assert key_base("prova_tipo1.pdf") is None
    assert key_base("prova_tipo_1.pdf") is None
    assert key_base("simulado_comentado.pdf") is None
