"""S-328: no pdf_layout, mencao a alternativa errada no cabecalho da
resolucao ("alternativa B esta incorreta", "quem marcou a letra B
errou") virava gabarito B. Correcao: rejeitar mencao seguida de
incorreta/errada/errou na janela curta; forma explicita segue.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.pdf_layout import _answer_of


def test_mencao_a_errada_nao_e_gabarito():
    assert _answer_of([], "A alternativa B está incorreta, pois o "
                          "prazo é outro.") is None
    assert _answer_of([], "Quem marcou a letra B errou o prazo "
                          "previsto em lei.") is None
    assert _answer_of([], "A letra C está errada porque o artigo "
                          "diz o contrário.") is None


def test_forma_explicita_segue_valendo():
    assert _answer_of([], "A alternativa correta é a C.") == "C"
    assert _answer_of([], "Gabarito: B") == "B"
    assert _answer_of([], "alternativa D") == "D"
