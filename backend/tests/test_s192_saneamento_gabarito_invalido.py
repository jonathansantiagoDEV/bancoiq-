"""S-192 varredura 2026-12-24: saneamento x gabarito invalido.

sanear(): gabaritos do grupo de duplicadas eram os correct_option crus.
Copia legada com gabarito invalido ("F"/" "/alternativa vazia) +
copia com gabarito valido virava "gabarito conflitante": nada mesclava
e as duas iam para a Curadoria. Minuscula ("b" x "B") tambem divergia.
Conflito de verdade (valido x valido diferente) segue na Curadoria.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s192-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"

from app import main as main_mod  # noqa: E402,F401
from app.database import SessionLocal  # noqa: E402
from app.models import Question, SourceFile  # noqa: E402
from app.services import saneamento  # noqa: E402

OPTS = {"A": "alfa", "B": "beta", "C": "gama", "D": "delta", "E": "epsilon"}


def _q(db, arq, owner, statement, gabarito, option_e=None):
    q = Question(owner_id=owner, source_file_id=arq.id,
                 subject="Direito Constitucional", topic="Teste",
                 statement=statement, option_a=OPTS["A"], option_b=OPTS["B"],
                 option_c=OPTS["C"], option_d=OPTS["D"],
                 option_e=OPTS["E"] if option_e is None else option_e,
                 correct_option=gabarito, explanation="porque sim mesmo",
                 answer_verified=False, needs_review=False,
                 review_reasons="")
    db.add(q)
    db.flush()
    return q


def _cenario(owner, statement, gabs, option_e=None):
    db = SessionLocal()
    try:
        arq = SourceFile(owner_id=owner, original_name="a.pdf",
                         stored_path=f"{_tmp}/a.pdf",
                         mime_type="application/pdf", sha256="b" * 64,
                         extracted_text="texto")
        db.add(arq)
        db.flush()
        for g in gabs:
            _q(db, arq, owner, statement, g, option_e=option_e)
        db.commit()
        rel = saneamento.sanear(db, owner, aplicar=True)
        restantes = (db.query(Question).filter_by(owner_id=owner)
                     .order_by(Question.id).all())
        return rel, [(q.correct_option, q.needs_review) for q in restantes]
    finally:
        db.close()


def test_invalido_x_valido_mescla_sem_conflito():
    rel, restantes = _cenario(
        "user:192a", "Questao duplicada um sobre principios constitucionais?",
        ["F", "B"])
    assert rel["grupos_com_gabarito_divergente"] == 0, rel
    assert rel["duplicadas_removidas"] == 1, rel
    assert restantes == [("B", False)], restantes


def test_minuscula_x_maiuscula_sem_conflito():
    rel, restantes = _cenario(
        "user:192b", "Questao duplicada dois sobre direitos fundamentais?",
        ["b", "B"])
    assert rel["grupos_com_gabarito_divergente"] == 0, rel
    assert rel["duplicadas_removidas"] == 1, rel
    assert restantes[0][0].strip().upper() == "B", restantes


def test_valido_x_valido_diferente_segue_conflito():
    rel, restantes = _cenario(
        "user:192c", "Questao duplicada tres sobre organizacao do Estado?",
        ["A", "B"])
    assert rel["grupos_com_gabarito_divergente"] == 1, rel
    assert rel["duplicadas_removidas"] == 0, rel
    assert len(restantes) == 2, restantes
