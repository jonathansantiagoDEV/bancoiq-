"""S-444: "prova_gabarito_definitivo2.pdf" e
"prova_respostas_oficiais.pdf" nao pareavam com "prova.pdf"
(key_base=None, lidos como questoes) e os pelados
"gabarito_definitivo2.pdf"/"respostas_oficiais.pdf" pareavam
com base errada ("definitivo2"/"oficiais"). Qualificador com
digito grudado (definitivo2/oficial2) e plural (oficiais/
definitivas) sao o mesmo qualificador dos S-354/S-375/S-383.
Sem gabarito/respostas no nome continua nao pareando."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.answer_key import base_name, key_base


def test_definitivo2_e_oficiais_pareiam_com_a_prova():
    for nome in ("prova_gabarito_definitivo2.pdf",
                 "prova_gabarito_oficial2.pdf",
                 "prova_gabarito_preliminar2.pdf",
                 "prova_respostas_oficiais.pdf",
                 "prova_respostas_definitivas.pdf",
                 "prova_gabaritos_oficiais.pdf",
                 "prova_respostas_oficiais_comentadas.pdf",
                 "gabarito_definitivo2_prova.pdf",
                 "respostas_oficiais_prova.pdf"):
        assert key_base(nome) == "prova", nome
    assert key_base("prova_respostas_oficiais.pdf") == \
        base_name("prova.pdf")


def test_definitivo2_oficiais_pelado_sem_base():
    assert key_base("gabarito_definitivo2.pdf") == ""
    assert key_base("respostas_oficiais.pdf") == ""
    assert key_base("gabarito_oficial2.pdf") == ""


def test_qualificador_sem_gabarito_nao_e_arquivo_de_gabarito():
    assert key_base("prova_oficial.pdf") is None
    assert key_base("prova_definitivo2.pdf") is None
    assert key_base("prova_oficiais.pdf") is None
    assert key_base("prova.pdf") is None
