"""S-662: nome de arquivo de gabarito com qualificador
"apos_julgamento_dos_recursos"/"apos_os_recursos" nao pareava
com a prova -- e o pelado pareava com a base errada
("apos_julgamento_dos_recursos") --, embora "_apos_recursos"
ja fosse qualificador (S-650) e o mesmo qualificador valha no
texto (S-661). Sem gabarito/respostas no nome continua nao
pareando, e o qualificador na base da prova fica na base."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-teste.db")

from app.services.answer_key import extract_key, key_base  # noqa: E402


def test_qualificador_apos_julgamento_pareia_com_a_prova():
    assert key_base(
        "prova_gabarito_apos_julgamento_dos_recursos.pdf") == "prova"
    assert key_base("prova_gabarito_apos_os_recursos.pdf") == "prova"
    assert key_base(
        "prova_gabarito_pos_julgamento_dos_recursos.pdf") == "prova"
    assert key_base(
        "gabarito_apos_julgamento_dos_recursos_prova.pdf") == "prova"


def test_pelado_sem_base_nomeada():
    assert key_base("gabarito_apos_julgamento_dos_recursos.pdf") == ""
    assert key_base("gabarito_apos_os_recursos.pdf") == ""


def test_titulo_apos_julgamento_na_mesma_linha_das_letras():
    assert extract_key(
        "Gabarito após o julgamento dos recursos: B C D A E") == \
        {1: "B", 2: "C", 3: "D", 4: "A", 5: "E"}


def test_sem_gabarito_nao_pareia_e_base_preservada():
    assert key_base("prova_apos_julgamento_dos_recursos.pdf") is None
    assert key_base(
        "prova_apos_julgamento_dos_recursos_gabarito.pdf") == \
        "prova_apos_julgamento_dos_recursos"


if __name__ == "__main__":
    test_qualificador_apos_julgamento_pareia_com_a_prova()
    test_pelado_sem_base_nomeada()
    test_titulo_apos_julgamento_na_mesma_linha_das_letras()
    test_sem_gabarito_nao_pareia_e_base_preservada()
    print("S-662 OK")
