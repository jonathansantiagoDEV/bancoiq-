"""S-244 GRAVE: importacao de usuario comum nao escreve na base.

build_questions dedup contra owners_visiveis (inclui a base
local-dev de quem ativou) e, na duplicada, marcava Curadoria ou
preenchia gabarito verificado direto na copia encontrada, sem
conferir o dono. Usuario comum importando questao igual a da base
com gabarito diferente tirava a questao da base de TODOS
(needs_review) ou gravava gabarito "verificado" dele na base
compartilhada. Curadoria/saneamento ja exigiam admin para mexer
em local-dev; a importacao furava a guarda.

Regra: so muta a copia quem e dono dela, ou admin sobre a base.
Copia propria prefere a da base quando as duas existem.
"""
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s244-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"

from app import main as main_mod  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.models import BancoUsuario, Question, SourceFile, User  # noqa: E402

OPTS = {"A": "alfa", "B": "beta", "C": "gama", "D": "delta", "E": "epsilon"}


def _questao(db, arq, owner, statement, gabarito):
    q = Question(owner_id=owner, source_file_id=arq.id,
                 subject="Direito Constitucional", topic="Teste",
                 statement=statement, option_a=OPTS["A"], option_b=OPTS["B"],
                 option_c=OPTS["C"], option_d=OPTS["D"], option_e=OPTS["E"],
                 correct_option=gabarito, explanation="porque sim",
                 answer_verified=bool(gabarito), needs_review=False,
                 review_reasons="")
    db.add(q)
    db.flush()
    return q


def _parsed(num, statement, correct):
    return {"number": num, "statement": statement, "options": dict(OPTS),
            "correct": correct, "explanation": "porque sim",
            "legal_basis": "", "subject": "Direito Constitucional",
            "topic": "Teste", "original_subject": "Direito Constitucional",
            "problems": []}


def _importar(db, owner, nome, questions):
    rec = SourceFile(owner_id=owner, original_name=nome,
                     stored_path=f"{_tmp}/{nome}", mime_type="application/pdf",
                     sha256="c" * 64, extracted_text="texto")
    db.add(rec)
    db.commit()
    original = main_mod.extract_questions
    main_mod.extract_questions = lambda *a, **k: (
        {"questions": questions, "found": len(questions)},
        "leitor automático", "")
    try:
        return main_mod.build_questions(db, rec, permitir_ia=False)
    finally:
        main_mod.extract_questions = original


def test_importacao_comum_nao_mexe_na_base():
    db = SessionLocal()
    sufixo = uuid.uuid4().hex[:8]
    try:
        # user:1 = primeira conta (admin pelo fallback); user:2 comum
        for uid, email in ((1, "admin@exemplo.com"), (2, "comum@exemplo.com")):
            if db.get(User, uid) is None:
                db.add(User(id=uid, email=email, password_hash="x"))
            linha = db.get(BancoUsuario, f"user:{uid}")
            if linha is None:
                db.add(BancoUsuario(owner_id=f"user:{uid}", base_ativada=True))
            else:
                linha.base_ativada = True
        db.flush()
        arq_base = SourceFile(owner_id="local-dev", original_name="base.pdf",
                              stored_path=f"{_tmp}/base.pdf",
                              mime_type="application/pdf", sha256="a" * 64,
                              extracted_text="texto")
        db.add(arq_base)
        db.flush()
        conflito = _questao(db, arq_base, "local-dev",
                            f"Questão da base em conflito {sufixo}?", "A")
        sem_gab = _questao(db, arq_base, "local-dev",
                           f"Questão da base sem gabarito {sufixo}?", None)
        ambas_base = _questao(db, arq_base, "local-dev",
                              f"Questão nas duas cópias {sufixo}?", "A")
        arq_proprio = SourceFile(owner_id="user:2", original_name="proprio.pdf",
                                 stored_path=f"{_tmp}/p.pdf",
                                 mime_type="application/pdf", sha256="b" * 64,
                                 extracted_text="texto")
        db.add(arq_proprio)
        db.flush()
        ambas_propria = _questao(db, arq_proprio, "user:2",
                                 f"Questão nas duas cópias {sufixo}?", "A")
        db.commit()
        ids = (conflito.id, sem_gab.id, ambas_base.id, ambas_propria.id)

        # comum importa: conflito B x A, preenchimento E, conflito nas duas
        _importar(db, "user:2", "nova.pdf", [
            _parsed(1, f"Questão da base em conflito {sufixo}?", "B"),
            _parsed(2, f"Questão da base sem gabarito {sufixo}?", "E"),
            _parsed(3, f"Questão nas duas cópias {sufixo}?", "B"),
        ])
        db.expire_all()
        q1, q2, q3, q4 = (db.get(Question, i) for i in ids)
        # base intacta nos tres casos
        assert q1.correct_option == "A" and not q1.needs_review, \
            (q1.correct_option, q1.needs_review, q1.review_reasons)
        assert not q2.correct_option and not q2.answer_verified, \
            (q2.correct_option, q2.answer_verified)
        assert q3.correct_option == "A" and not q3.needs_review, \
            (q3.correct_option, q3.needs_review)
        # copia propria recebe o conflito (Curadoria do dono)
        assert q4.correct_option == "A" and q4.needs_review, \
            (q4.correct_option, q4.needs_review)
        assert "conflitante" in (q4.review_reasons or "")

        # admin importando sobre a base continua podendo preencher
        _importar(db, "user:1", "admin.pdf", [
            _parsed(1, f"Questão da base sem gabarito {sufixo}?", "E"),
        ])
        db.expire_all()
        q2 = db.get(Question, ids[1])
        assert q2.correct_option == "E" and q2.answer_verified, \
            (q2.correct_option, q2.answer_verified)
    finally:
        db.close()


if __name__ == "__main__":
    test_importacao_comum_nao_mexe_na_base()
    print("PASS s244")
