"""S-591: arquivo de gabarito de certo/errado so com as
palavras soltas em ordem ("CERTO ERRADO CERTO", uma por linha,
"VERDADEIRO FALSO ...") devolvia {} no extract_key, embora as
letras soltas A-E ja valessem na mesma posicao (S-504), a
anulada por extenso ja ocupasse a posicao (S-566) e
CERTO/ERRADO ja fossem valor de gabarito no resto do parser.
A ordem e a numeracao 1..n; misto letra+palavra e prosa
continuam sem gabarito (nunca inventar)."""
import os
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test_s591.db")

from app.services.answer_key import apply_key, extract_key  # noqa: E402

_ESPERADO = {1: "CERTO", 2: "ERRADO", 3: "CERTO"}


def test_certo_errado_soltos_em_ordem():
    assert extract_key("CERTO ERRADO CERTO") == _ESPERADO
    assert extract_key("GABARITO\nCerto\nErrado\nCerto\n") == _ESPERADO
    assert extract_key("CERTO, ERRADO, CERTO") == _ESPERADO
    assert extract_key("VERDADEIRO FALSO VERDADEIRO") == _ESPERADO
    assert extract_key("CERTO ANULADA ERRADO CERTO") == \
        {1: "CERTO", 3: "ERRADO", 4: "CERTO"}


def test_aplica_nas_questoes_certo_errado():
    questoes = [
        SimpleNamespace(source_question_number=str(n),
                        option_a="Certo", option_b="Errado",
                        option_c="", option_d="", option_e="",
                        correct_option="", answer_verified=False,
                        needs_review=False, review_reasons="")
        for n in (1, 2, 3)]
    assert apply_key(questoes, extract_key("CERTO ERRADO CERTO")) == 3
    assert [q.correct_option for q in questoes] == ["A", "B", "A"]


def test_misto_e_prosa_nao_inventam():
    assert extract_key("B CERTO D") == {}
    assert extract_key("As respostas sao CERTO ERRADO CERTO.") == {}
    assert extract_key("CERTO ERRADO") == {}


if __name__ == "__main__":
    test_certo_errado_soltos_em_ordem()
    test_aplica_nas_questoes_certo_errado()
    test_misto_e_prosa_nao_inventam()
    print("S-591 OK")
