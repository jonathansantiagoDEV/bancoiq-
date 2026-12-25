"""S-198 varredura 2026-12-24: importacao grava gabarito cru.

build_questions gravava correct_option=q["correct"] sem normalizar e
answer_verified=bool(correct): gabarito importado minusculo ("b")
gravava minusculo, e invalido ("F"/" "/alternativa do gabarito
vazia) gravava como se fosse gabarito, com answer_verified=True, e
sumia das contagens de pendentes do resumo da importacao (nao era
pending_answer nem with_answer). Correcao na raiz em
saneamento.curar: minuscula normaliza, invalido vale ausente (vai
para a Curadoria como "sem gabarito valido", pending_answer conta).
"""
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s198-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"

from app import main as main_mod  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.models import Question, SourceFile  # noqa: E402

OPTS = {"A": "alfa", "B": "beta", "C": "gama", "D": "delta", "E": "epsilon"}


def _parsed(num, statement, correct, option_e=None):
    opts = dict(OPTS)
    if option_e is not None:
        opts["E"] = option_e
    return {"number": num, "statement": statement, "options": opts,
            "correct": correct, "explanation": "porque sim",
            "legal_basis": "", "subject": "Direito Constitucional",
            "topic": "Teste", "original_subject": "Direito Constitucional",
            "problems": []}


def test_importacao_normaliza_gabarito():
    db = SessionLocal()
    try:
        suf = uuid.uuid4().hex[:8]
        arq = SourceFile(owner_id="user:1", original_name="prova.pdf",
                         stored_path=f"{_tmp}/p.pdf",
                         mime_type="application/pdf", sha256=(suf * 8)[:64],
                         extracted_text="texto")
        db.add(arq)
        db.commit()
        casos = [
            (f"Questão um sobre direitos fundamentais {suf}?", "b", None),
            (f"Questão dois sobre direitos sociais {suf}?", "F", None),
            (f"Questão três sobre direitos políticos {suf}?", " ", None),
            (f"Questão quatro sobre nacionalidade {suf}?", "E", "   "),
            (f"Questão cinco sobre partidos políticos {suf}?", "A", None),
            (f"Questão seis sobre ordem econômica {suf}?", None, None),
        ]
        questions = [_parsed(i + 1, st, gab, oe)
                     for i, (st, gab, oe) in enumerate(casos)]
        original = main_mod.extract_questions
        main_mod.extract_questions = lambda *a, **k: (
            {"questions": questions, "found": len(questions)},
            "leitor automático", "")
        try:
            resumo = main_mod.build_questions(db, arq, permitir_ia=False)
        finally:
            main_mod.extract_questions = original

        db.expire_all()
        estado = {q.statement: q for q in
                  db.query(Question).filter_by(source_file_id=arq.id).all()}
        assert len(estado) == 6, estado.keys()
        # minuscula valida normaliza e verifica
        q1 = estado[casos[0][0]]
        assert q1.correct_option == "B" and q1.answer_verified \
            and not q1.needs_review, \
            (q1.correct_option, q1.answer_verified, q1.review_reasons)
        # invalido vale ausente: sem gabarito, nao verificado, Curadoria
        for st, _gab, _oe in casos[1:4]:
            q = estado[st]
            assert not q.correct_option and not q.answer_verified \
                and q.needs_review, \
                (st, q.correct_option, q.answer_verified)
            assert "sem gabarito válido" in (q.review_reasons or ""), \
                (st, q.review_reasons)
        # valido e ausente seguem como antes
        q5 = estado[casos[4][0]]
        assert q5.correct_option == "A" and q5.answer_verified \
            and not q5.needs_review
        q6 = estado[casos[5][0]]
        assert not q6.correct_option and not q6.answer_verified
        # resumo: 2 com gabarito, 4 aguardando gabarito (3 invalidos
        # + 1 ausente), nenhum some da conta
        assert resumo["with_answer"] == 2, resumo
        assert resumo["pending_answer"] == 4, resumo
    finally:
        db.close()


if __name__ == "__main__":
    test_importacao_normaliza_gabarito()
    print("PASS s198")
