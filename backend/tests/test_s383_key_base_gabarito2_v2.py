"""S-383: "prova_gabarito2.pdf" / "prova_gabarito_v2.pdf" nao
pareavam com "prova.pdf" (key_base=None, lidos como questoes) e
"gabarito_v2.pdf" pareava com base errada "v2". Sem gabarito/
respostas no nome, "_v2" sozinho continua nao pareando."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.answer_key import base_name, key_base


def test_gabarito2_e_v2_pareiam_com_a_prova():
    for nome in ("prova_gabarito2.pdf", "prova_gabarito_2.pdf",
                 "prova_gabarito_v2.pdf", "prova_gabarito-v2.pdf",
                 "prova_gabarito_oficial_v2.pdf",
                 "prova_gabarito_v2_oficial.pdf",
                 "prova_respostas2.pdf", "gabarito2_prova.pdf"):
        assert key_base(nome) == "prova", nome
    assert key_base("prova_gabarito_v2.pdf") == base_name("prova.pdf")


def test_gabarito2_v2_pelado_sem_base():
    assert key_base("gabarito2.pdf") == ""
    assert key_base("gabarito_v2.pdf") == ""
    assert key_base("gabarito_2.pdf") == ""


def test_v2_sem_gabarito_nao_e_arquivo_de_gabarito():
    assert key_base("prova_v2.pdf") is None
    assert key_base("prova2.pdf") is None
    # versao e da prova: base preserva o _v2 dela
    assert key_base("prova_v2_gabarito.pdf") == "prova_v2"
