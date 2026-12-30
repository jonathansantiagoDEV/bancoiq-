"""S-650: nome de arquivo de gabarito com qualificador
"apos_recursos"/"pos_recursos" ("prova_gabarito_apos_recursos")
nao pareava com a prova -- e o pelado ("gabarito_apos_recursos")
pareava com a base errada ("apos_recursos") --, embora
"_revisado"/"_retificado" ja fossem qualificador (S-627) e o
mesmo qualificador valha no texto (S-649). Sem
gabarito/respostas no nome ("prova_apos_recursos") continua nao
pareando, e o qualificador na base da prova fica na base."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.answer_key import extract_key, key_base  # noqa: E402


def test_qualificador_apos_recursos_pareia_com_a_prova():
    assert key_base("prova_gabarito_apos_recursos.pdf") == "prova"
    assert key_base("prova_gabarito_pos_recursos.pdf") == "prova"
    assert key_base("prova_gabarito_oficial_apos_recursos.pdf") == "prova"
    assert key_base("prova_respostas_apos_recursos.pdf") == "prova"
    assert key_base("gabarito_apos_recursos_prova.pdf") == "prova"


def test_pelado_sem_base_nomeada():
    assert key_base("gabarito_apos_recursos.pdf") == ""
    assert key_base("gabarito_pos_recursos.pdf") == ""


def test_titulo_apos_recursos_na_mesma_linha_das_letras():
    assert extract_key("Gabarito após recursos: B C D A E") == \
        {1: "B", 2: "C", 3: "D", 4: "A", 5: "E"}


def test_sem_gabarito_nao_pareia_e_base_preservada():
    assert key_base("prova_apos_recursos.pdf") is None
    assert key_base("prova_pos_recursos.pdf") is None
    assert key_base("prova_apos_recursos_gabarito.pdf") == \
        "prova_apos_recursos"


if __name__ == "__main__":
    test_qualificador_apos_recursos_pareia_com_a_prova()
    test_pelado_sem_base_nomeada()
    test_titulo_apos_recursos_na_mesma_linha_das_letras()
    test_sem_gabarito_nao_pareia_e_base_preservada()
    print("S-650 OK")
