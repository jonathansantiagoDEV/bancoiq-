"""S-518: arquivo "prova_chave_de_respostas.pdf" pareava com a
base errada ("prova_chave_de") e "chave_de_respostas_prova.pdf" /
o pelado "chave_de_respostas.pdf" nao pareavam -- o gabarito era
lido como questoes ou nunca aplicado, embora o titulo "chave de
respostas" ja fosse cabeca de gabarito no texto (GAB_HEADING).
"chave (de)" antes de gabarito/respostas e so o nome da mesma
cabeca; "chave" sozinha continua nao sendo arquivo de gabarito."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.answer_key import base_name, key_base


def test_chave_de_respostas_pareia_com_a_prova():
    for nome in ("prova_chave_de_respostas.pdf",
                 "prova_chave_respostas.pdf",
                 "prova_chave_de_gabarito.pdf",
                 "chave_de_respostas_prova.pdf"):
        assert key_base(nome) == "prova", nome
    assert key_base("prova_chave_de_respostas.pdf") == \
        base_name("prova.pdf")


def test_chave_de_respostas_pelado_e_chave_sozinha():
    assert key_base("chave_de_respostas.pdf") == ""
    assert key_base("prova_chave.pdf") is None
    assert key_base("chave_prova.pdf") is None
    assert key_base("prova.pdf") is None
