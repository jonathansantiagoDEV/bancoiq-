"""S-498: questao legada com NULL em campo texto (subject, topic,
statement, option_*, explanation, legal_basis, exam_board, orgao,
cargo, nivel, fonte) derrubava a listagem inteira: o QuestionOut
exige str e default so vale campo ausente, nao None explicito —
uma linha suja virava 500 em GET /questions e /questions/sessao.

Leitura degrada so o campo NULL (vazio), sem esconder a questao
nem mexer nos campos bons.
"""
import os
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s498-")
os.environ.setdefault("DATABASE_URL", "sqlite:///" + os.path.join(_tmp, "t.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from app.schemas import QuestionOut  # noqa: E402

_CAMPOS_TEXTO = ["subject", "topic", "statement", "option_a", "option_b",
                 "option_c", "option_d", "option_e", "explanation",
                 "legal_basis", "exam_board", "orgao", "cargo", "nivel",
                 "fonte"]


def _questao(**kw):
    base = dict(id=1, review_reasons="", subject="Direito Constitucional",
                topic="Art. 5", statement="Enunciado?", option_a="A",
                option_b="B", option_c="C", option_d="D", option_e="E",
                correct_option="A", explanation="Porque sim.",
                legal_basis="CF art. 5", source_question_number=None,
                source_file_id=None, exam_board="FCC", year=2024,
                orgao="DPE", cargo="Tecnico", nivel="medio",
                fonte="oficial_fcc")
    base.update(kw)
    return SimpleNamespace(**base)


def test_questionout_null_legado_nao_derruba_lista():
    suja = _questao(**{c: None for c in _CAMPOS_TEXTO})
    boa = _questao(id=2)
    out = [QuestionOut.model_validate(q) for q in (suja, boa)]
    for campo in _CAMPOS_TEXTO:
        assert getattr(out[0], campo) == "", (campo, out[0])
    assert out[0].id == 1 and out[0].correct_option == "A", out[0]
    assert out[1].subject == "Direito Constitucional", out[1]
    assert out[1].statement == "Enunciado?", out[1]
    assert out[1].exam_board == "FCC" and out[1].year == 2024, out[1]


if __name__ == "__main__":
    test_questionout_null_legado_nao_derruba_lista()
    print("S-498 OK")
