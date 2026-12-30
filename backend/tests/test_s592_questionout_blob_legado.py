"""S-592: questao legada fora de tipo derrubava a listagem: o
QuestionOut so degradava NULL (S-498) — BLOB invalido em campo
texto (review_reasons nem estava na lista), correct_option BLOB
e year/source_file_id em texto lixo/NaN viravam ValidationError
e GET /questions inteiro caia por uma linha suja (classe
S-511/S-583, que ja cobriram UsuarioOut/MapaOut).

Nao-texto degrada so o campo (vazio/None), texto numerico vale
como numero e lixo vale None, sem esconder a questao.
"""
import json
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s592-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from app.schemas import QuestionOut  # noqa: E402


def _questao(**kw):
    base = dict(id=1, review_reasons="", subject="Direito Constitucional",
                topic="Art. 5", statement="Enunciado?", option_a="A",
                option_b="B", option_c="C", option_d="D", option_e="E",
                correct_option="A", explanation="Porque sim.",
                legal_basis="CF art. 5", source_question_number="3",
                source_file_id=7, exam_board="FCC", year=2024,
                orgao="DPE", cargo="Tecnico", nivel="medio",
                fonte="oficial_fcc")
    base.update(kw)
    return SimpleNamespace(**base)


def test_questionout_blob_e_lixo_degrada_so_o_campo():
    suja = _questao(review_reasons=b"\xff", subject=b"\xff",
                    topic=123, correct_option=b"\xff",
                    source_question_number=b"\xff",
                    source_file_id="lixo", year="lixo")
    out = QuestionOut.model_validate(suja)
    json.dumps(out.model_dump(), allow_nan=False)
    assert out.review_reasons == "" and out.subject == "", out
    assert out.topic == "" and out.correct_option is None, out
    assert out.source_question_number is None, out
    assert out.source_file_id is None and out.year is None, out
    # campos bons da mesma linha seguem intactos
    assert out.statement == "Enunciado?" and out.exam_board == "FCC", out


def test_questionout_texto_numerico_vale_como_numero():
    out = QuestionOut.model_validate(
        _questao(source_file_id="12", year="2023",
                 source_question_number=9))
    assert out.source_file_id == 12 and out.year == 2023, out
    assert out.source_question_number == "9", out
    nan = QuestionOut.model_validate(
        _questao(year=float("nan"), source_file_id=float("inf")))
    assert nan.year is None and nan.source_file_id is None, nan
    boa = QuestionOut.model_validate(_questao())
    assert boa.year == 2024 and boa.correct_option == "A", boa


if __name__ == "__main__":
    test_questionout_blob_e_lixo_degrada_so_o_campo()
    test_questionout_texto_numerico_vale_como_numero()
    print("S-592 OK")
