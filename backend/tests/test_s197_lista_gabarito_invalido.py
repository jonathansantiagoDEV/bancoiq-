"""S-197 varredura 2026-12-24: lista do acervo sem gabarito cru.

GET /questions devolvia correct_option gravado cru: gabarito
legado minusculo ("a") nunca igualava a letra marcada ("A") na
tela, e gabarito invalido ("F"/" "/alternativa do gabarito
vazia) saia como verdade (mesma classe do S-182..S-196; o
S-185 normalizou a sessao e deixou a lista). Correcao so na
leitura: minuscula valida normaliza, invalido sai None; a
questao continua na lista (quem decide curadoria e
needs_review) e o dado gravado nao muda.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s197-")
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
    ({}, "A"),  # valida
    ({"statement": "Gabarito minusculo?", "correct_option": "a"}, "A"),
    ({"statement": "Gabarito fora de A-E?", "correct_option": "F"}, None),
    ({"statement": "Gabarito espaco?", "correct_option": " "}, None),
    ({"statement": "Sem gabarito?", "correct_option": None}, None),
    ({"statement": "Gabarito em alternativa vazia?",
      "correct_option": "E", "option_e": "   "}, None),
]


def _semear():
    db = SessionLocal()
    try:
        for kw, _ in _CASOS:
            base = dict(owner_id="aluno:aparelho-s197",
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


def test_lista_normaliza_gabarito_e_oculta_invalido():
    _semear()
    r = client.get("/questions?aluno=aparelho-s197")
    assert r.status_code == 200, (r.status_code, r.text)
    dados = r.json()
    # nenhuma questao some da lista; so o gabarito sai saneado
    assert len(dados) == len(_CASOS), dados
    assert [q["correct_option"] for q in dados] == \
        [esperado for _, esperado in _CASOS], dados
    # dado gravado intacto
    db = SessionLocal()
    try:
        gravados = [q.correct_option for q in
                    db.query(Question).order_by(Question.id).all()]
    finally:
        db.close()
    assert gravados == ["A", "a", "F", " ", None, "E"], gravados
