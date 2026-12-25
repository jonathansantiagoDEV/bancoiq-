"""S-189 varredura 2026-12-24: curadoria sem_gabarito honesto.

GET /acervo/problemas calculava sem_gabarito = not correct_option.
Questao em revisao com gabarito invalido ("F", " ") ou gabarito em
alternativa vazia aparecia como se tivesse gabarito: a curadoria de
1 clique nao era oferecida e o gabarito invalido ia para a tela como
verdade (mesma classe do S-182/S-183/S-185/S-186/S-188). Gabarito
minusculo ("a") e valido: sai normalizado em maiuscula.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s189-")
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
    ("Valida?", {}),
    ("Minusculo?", {"correct_option": "a"}),
    ("Fora de A-E?", {"correct_option": "F"}),
    ("Espaco?", {"correct_option": " "}),
    ("Ausente?", {"correct_option": None}),
    ("Alternativa vazia?", {"correct_option": "E", "option_e": "   "}),
]


def _semear():
    db = SessionLocal()
    try:
        for enunciado, kw in _CASOS:
            base = dict(owner_id="aluno:aparelho-s189",
                        subject="Direito Constitucional",
                        topic="Fundamentais", nivel="medio",
                        statement=enunciado,
                        option_a="certa", option_b="b", option_c="c",
                        option_d="d", option_e="e", correct_option="A",
                        answer_verified=False, needs_review=True,
                        review_reasons="teste s189")
            base.update(kw)
            db.add(Question(**base))
        db.commit()
    finally:
        db.close()


def test_curadoria_sem_gabarito_so_com_gabarito_valido():
    _semear()
    r = client.get("/acervo/problemas?aluno=aparelho-s189")
    assert r.status_code == 200, (r.status_code, r.text)
    dados = {q["enunciado"]: q for q in r.json()}
    assert dados["Valida?"]["sem_gabarito"] is False, dados
    assert dados["Valida?"]["gabarito"] == "A", dados
    assert dados["Minusculo?"]["sem_gabarito"] is False, dados
    assert dados["Minusculo?"]["gabarito"] == "A", dados
    for enunciado in ("Fora de A-E?", "Espaco?", "Ausente?",
                      "Alternativa vazia?"):
        assert dados[enunciado]["sem_gabarito"] is True, dados
        assert dados[enunciado]["gabarito"] is None, dados
