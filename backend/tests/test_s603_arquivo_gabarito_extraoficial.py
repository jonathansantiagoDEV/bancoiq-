"""S-603: nome de arquivo de gabarito com qualificador
"extraoficial"/"completo"/"atualizado"/"da_banca"
("prova_gabarito_extraoficial", pelado "gabarito_da_banca")
nao pareava com a prova -- e o pelado pareava com a base
errada ("extraoficial"/"da_banca") --, embora
"_oficial"/"_comentado"/"_da_prova" ja fossem qualificador
(S-354/S-444/S-541). Sem gabarito/respostas no nome
("prova_extraoficial") continua nao pareando, e o qualificador
na base da prova ("prova_extraoficial_gabarito") fica na base."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services.answer_key import key_base  # noqa: E402


def test_qualificador_novo_pareia_com_a_prova():
    assert key_base("prova_gabarito_extraoficial.pdf") == "prova"
    assert key_base("prova_gabarito_completo.pdf") == "prova"
    assert key_base("prova_gabarito_atualizado.pdf") == "prova"
    assert key_base("prova_gabarito_da_banca.pdf") == "prova"
    assert key_base("prova_respostas_extraoficiais.pdf") == "prova"


def test_pelado_sem_base_nomeada():
    assert key_base("gabarito_extraoficial.pdf") == ""
    assert key_base("gabarito_da_banca.pdf") == ""


def test_sem_gabarito_nao_pareia_e_base_preservada():
    assert key_base("prova_extraoficial.pdf") is None
    assert key_base("prova_da_banca.pdf") is None
    assert key_base("prova_extraoficial_gabarito.pdf") == \
        "prova_extraoficial"


if __name__ == "__main__":
    test_qualificador_novo_pareia_com_a_prova()
    test_pelado_sem_base_nomeada()
    test_sem_gabarito_nao_pareia_e_base_preservada()
    print("S-603 OK")
