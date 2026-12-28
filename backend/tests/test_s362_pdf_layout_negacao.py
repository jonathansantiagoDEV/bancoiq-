"""S-362: no pdf_layout, mencao negada ("alternativa B nao esta
correta", "letra B e falsa", "alternativa B nao e a correta")
virava gabarito B inventado — a guarda do S-328 so cobria
incorreta/errada/errou colados. E a declaracao explicita
"Resposta correta: C" nao era lida (SAYS_ANSWER sem "resposta")."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.pdf_layout import _answer_of


def test_mencao_negada_nao_e_gabarito():
    assert _answer_of([], "A alternativa B não está correta, pois "
                          "o prazo é outro.") is None
    assert _answer_of([], "A letra B é falsa segundo o artigo "
                          "citado na resolução.") is None
    assert _answer_of([], "A alternativa B não é a correta neste "
                          "caso concreto.") is None
    assert _answer_of([], "Quem marcou a letra B não acertou o "
                          "prazo previsto em lei.") is None


def test_negada_antes_da_explicita_nao_bloqueia():
    assert _answer_of([], "A alternativa B não está correta. "
                          "Gabarito: C.") == "C"


def test_resposta_explicita_vale():
    assert _answer_of([], "Resposta correta: C. O fundamento está "
                          "no artigo citado.") == "C"
    assert _answer_of([], "A alternativa correta é a C.") == "C"
    assert _answer_of([], "Gabarito: B") == "B"
