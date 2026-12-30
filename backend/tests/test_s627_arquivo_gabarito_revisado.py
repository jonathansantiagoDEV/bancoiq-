"""S-627: qualificador "revisado"/"retificado"/"corrigido" no
nome do arquivo de gabarito ("prova_gabarito_revisado.pdf" -- o
gabarito republicado apos revisao/retificacao da banca) nao
pareava com as questoes, e o pelado "gabarito_revisado.pdf"
pareava com a base errada "revisado", embora "atualizado"/
"completo"/"extraoficial" ja valessem (S-603). Sem
gabarito/respostas no nome ("prova_revisado") segue nao
pareando."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test.db")

from app.services.answer_key import key_base  # noqa: E402


def test_qualificador_revisado_retificado_corrigido():
    assert key_base("prova_gabarito_revisado.pdf") == "prova"
    assert key_base("prova_gabarito_retificado.pdf") == "prova"
    assert key_base("prova_gabarito_corrigido.pdf") == "prova"
    assert key_base("prova_respostas_revisadas.pdf") == "prova"
    assert key_base("gabarito_revisado.pdf") == ""


def test_sem_gabarito_no_nome_nao_pareia():
    assert key_base("prova_revisado.pdf") is None
    assert key_base("prova_corrigida.pdf") is None


if __name__ == "__main__":
    test_qualificador_revisado_retificado_corrigido()
    test_sem_gabarito_no_nome_nao_pareia()
    print("S-627 OK")
