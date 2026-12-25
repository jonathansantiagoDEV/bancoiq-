"""S-191 varredura 2026-12-24: duplicada importada x gabarito invalido.

build_questions: copia ja no acervo com gabarito legado invalido
("F", " " ou gabarito em alternativa vazia) era tratada como
gabarito de verdade: importacao duplicada com gabarito valido
virava "gabarito conflitante", a copia ia para a Curadoria e o
gabarito valido nunca era aplicado. E gabarito importado invalido
preenchia copia sem gabarito como answer_verified. Conflito de
verdade (valido x valido diferente) segue indo para a Curadoria.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s191-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"

from app import main as main_mod  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.models import Question, SourceFile  # noqa: E402

OPTS = {"A": "alfa", "B": "beta", "C": "gama", "D": "delta", "E": "epsilon"}


def _existente(db, arq, statement, gabarito, option_e=None):
    q = Question(owner_id="user:1", source_file_id=arq.id,
                 subject="Direito Constitucional", topic="Teste",
                 statement=statement, option_a=OPTS["A"], option_b=OPTS["B"],
                 option_c=OPTS["C"], option_d=OPTS["D"],
                 option_e=OPTS["E"] if option_e is None else option_e,
                 correct_option=gabarito, explanation="porque sim",
                 answer_verified=False, needs_review=True,
                 review_reasons="sem gabarito válido")
    db.add(q)
    db.flush()
    return q


def _parsed(num, statement, correct, option_e=None):
    opts = dict(OPTS)
    if option_e is not None:
        opts["E"] = option_e
    return {"number": num, "statement": statement, "options": opts,
            "correct": correct, "explanation": "porque sim",
            "legal_basis": "", "subject": "Direito Constitucional",
            "topic": "Teste", "original_subject": "Direito Constitucional",
            "problems": []}


def test_duplicada_gabarito_invalido_nao_e_conflito():
    db = SessionLocal()
    try:
        antigo = SourceFile(owner_id="user:1", original_name="antiga.pdf",
                            stored_path=f"{_tmp}/a.pdf",
                            mime_type="application/pdf", sha256="a" * 64,
                            extracted_text="texto")
        db.add(antigo)
        db.flush()
        casos = [
            ("Questão um sobre direitos fundamentais?", "F", None, "A"),
            ("Questão dois sobre direitos sociais?", " ", None, "B"),
            ("Questão três sobre direitos políticos?", "E", "   ", "A"),
            ("Questão quatro em conflito de verdade?", "C", None, "A"),
            ("Questão cinco sem gabarito no acervo?", None, None, "F"),
        ]
        ids = {}
        for statement, gab, oe, _ngab in casos:
            ids[statement] = _existente(db, antigo, statement, gab, oe).id
        novo = SourceFile(owner_id="user:1", original_name="nova.pdf",
                          stored_path=f"{_tmp}/n.pdf",
                          mime_type="application/pdf", sha256="b" * 64,
                          extracted_text="texto")
        db.add(novo)
        db.commit()

        questions = [_parsed(i + 1, st, ngab, oe)
                     for i, (st, _g, oe, ngab) in enumerate(casos)]
        original = main_mod.extract_questions
        main_mod.extract_questions = lambda *a, **k: (
            {"questions": questions, "found": len(questions)},
            "leitor automático", "")
        try:
            main_mod.build_questions(db, novo, permitir_ia=False)
        finally:
            main_mod.extract_questions = original

        db.expire_all()
        estado = {st: db.get(Question, qid) for st, qid in ids.items()}
        # invalido no acervo + valido importado: preenche, sem conflito
        assert estado[casos[0][0]].correct_option == "A", estado[casos[0][0]].correct_option
        assert estado[casos[1][0]].correct_option == "B"
        assert estado[casos[2][0]].correct_option == "A"
        for st, *_ in casos[:3]:
            assert "conflitante" not in (estado[st].review_reasons or ""), \
                (st, estado[st].review_reasons)
        # conflito valido x valido segue Curadoria, sem trocar gabarito
        q4 = estado[casos[3][0]]
        assert q4.correct_option == "C" and q4.needs_review
        assert "conflitante" in (q4.review_reasons or "")
        # gabarito importado invalido nao preenche nem verifica
        q5 = estado[casos[4][0]]
        assert not q5.correct_option and not q5.answer_verified, \
            (q5.correct_option, q5.answer_verified)
    finally:
        db.close()


if __name__ == "__main__":
    test_duplicada_gabarito_invalido_nao_e_conflito()
    print("PASS s191")
