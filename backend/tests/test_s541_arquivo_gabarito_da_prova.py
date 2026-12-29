"""S-541: arquivo de gabarito com o qualificador "da prova"
("prova_gabarito_da_prova.pdf", pelado "gabarito_da_prova.pdf")
nao pareava com a prova -- era lido como arquivo de questoes e
o gabarito nunca era aplicado, embora "GABARITO DA PROVA" ja
fosse titulo de gabarito no texto (GAB_HEADING) e os outros
qualificadores ("_oficial", "_comentado", "_tipo_1") ja
pareassem. Sem gabarito/respostas no nome continua nao sendo
arquivo de gabarito."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.answer_key import base_name, key_base


def test_gabarito_da_prova_pareia_com_a_prova():
    for nome in ("prova_gabarito_da_prova.pdf",
                 "prova_respostas_da_prova.pdf",
                 "prova_gabarito_da_prova_tipo_1.pdf"):
        assert key_base(nome) == "prova", nome
    assert key_base("prova_gabarito_da_prova.pdf") == \
        base_name("prova.pdf")


def test_gabarito_da_prova_pelado_e_sem_marca():
    assert key_base("gabarito_da_prova.pdf") == ""
    assert key_base("prova_da_prova.pdf") is None
    assert key_base("prova.pdf") is None
