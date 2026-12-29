"""S-530: arquivo de gabarito com a abreviatura "gab"
("prova_gab.pdf", "gab_prova.pdf", pelado "gab.pdf") nao pareava
com a prova -- era lido como arquivo de questoes e o gabarito
nunca era aplicado, embora "Gab.: C" ja fosse cabeca de gabarito
no texto (S-481) e "gab" ja fosse coluna de gabarito no CSV.
"gabarito" inteiro segue valendo e nome sem gab/gabarito/
respostas continua nao sendo arquivo de gabarito."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.answer_key import base_name, key_base


def test_gab_abreviado_pareia_com_a_prova():
    for nome in ("prova_gab.pdf", "gab_prova.pdf",
                 "prova_gab_oficial.pdf"):
        assert key_base(nome) == "prova", nome
    assert key_base("prova_gab.pdf") == base_name("prova.pdf")
    assert key_base("prova_gabarito.pdf") == "prova"


def test_gab_pelado_e_sem_marca():
    assert key_base("gab.pdf") == ""
    assert key_base("prova.pdf") is None
    assert key_base("gabinete_prova.pdf") is None
