"""S-354: "simulado_gabarito_comentado.pdf" nao pareava com
"simulado.pdf" (key_base=None): o qualificador _comentado nao era
removido. Sem gabarito/respostas no nome, nao e arquivo de gabarito
("simulado_comentado" nao pareia errado)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.answer_key import base_name, key_base


def test_gabarito_comentado_pareia_com_a_prova():
    assert key_base("simulado_gabarito_comentado.pdf") == "simulado"
    assert key_base("simulado_gabarito_comentado.pdf") == \
        base_name("simulado.pdf")
    assert key_base("simulado - gabarito comentado.pdf") == "simulado"
    assert key_base("gabarito_comentado_simulado.pdf") == "simulado"
    assert key_base("simulado_gabarito_oficial_comentado.pdf") == "simulado"
    assert key_base("simulado_respostas_comentadas.pdf") == "simulado"


def test_gabarito_comentado_pelado_sem_base():
    # S-268: sem nome da prova, base "" (nao pareia com "comentado")
    assert key_base("gabarito_comentado.pdf") == ""
    assert key_base("gabarito.pdf") == ""


def test_comentado_sem_gabarito_nao_e_arquivo_de_gabarito():
    assert key_base("simulado_comentado.pdf") is None
    assert key_base("simulado.pdf") is None
    assert key_base("outro_gabarito_comentado.pdf") == "outro"
