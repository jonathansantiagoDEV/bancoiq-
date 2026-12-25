"""S-185 varredura 2026-12-24: sessao so com questao respondivel.

GET /questions/sessao monta a sessao para responder so com
needs_review/arquivada no filtro. Questao legada/importada nunca
revalidada (needs_review falso) com gabarito fora de A-E ("F",
" ", ausente), gabarito em alternativa vazia ou enunciado vazio
entrava na sessao impossivel de acertar (mesma classe do
S-182 simulado e do S-183 offline, na sessao comum). Gabarito
minusculo ("a") e respondivel: sai normalizado em maiuscula.
A lista /questions (acervo) nao muda: quem decide curadoria
continua needs_review.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s185-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Question  # noqa: E402

client = TestClient(app)

_CASOS = [
    {},  # valida
    {"statement": "Gabarito minusculo?", "correct_option": "a"},
    {"statement": "Gabarito fora de A-E?", "correct_option": "F"},
    {"statement": "Gabarito espaco?", "correct_option": " "},
    {"statement": "Sem gabarito?", "correct_option": None},
    {"statement": "Gabarito em alternativa vazia?",
     "correct_option": "E", "option_e": "   "},
    {"statement": "   "},
]


def _semear():
    db = SessionLocal()
    try:
        for kw in _CASOS:
            base = dict(owner_id="aluno:aparelho-s185",
                        subject="Direito Constitucional",
                        topic="Fundamentais", nivel="medio",
                        statement="Questao valida sobre direitos?",
                        option_a="certa", option_b="b", option_c="c",
                        option_d="d", option_e="e", correct_option="A",
                        answer_verified=True, needs_review=False)
            base.update(kw)
            db.add(Question(**base))
        db.commit()
    finally:
        db.close()


def test_sessao_exclui_questao_impossivel():
    _semear()
    r = client.get("/questions/sessao?tamanho=0&embaralhar=false"
                   "&aluno=aparelho-s185")
    assert r.status_code == 200, (r.status_code, r.text)
    dados = r.json()
    assert [q["statement"] for q in dados] == [
        "Questao valida sobre direitos?", "Gabarito minusculo?"], dados
    assert [q["correct_option"] for q in dados] == ["A", "A"]
