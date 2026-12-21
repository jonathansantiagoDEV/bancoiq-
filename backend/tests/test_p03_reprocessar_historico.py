"""P0.3 — reprocessar arquivo não pode dar IntegrityError nem perder histórico.

Arquivo com questões; aluno errou uma (attempt + revisão espaçada) e ela
está num simulado. Reprocessar deve transferir revisão/simulado/attempt
para a questão nova equivalente. Sem par equivalente, a antiga fica
arquivada (fora de sessão/acervo) com o histórico íntegro. Colisão de
unique na transferência não pode estourar. Falha no meio = rollback total.
SQLite com PRAGMA foreign_keys=ON (sem isso o bug não aparece).
Roda: python tests/test_p03_reprocessar_historico.py
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-p03-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/p03.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"

from sqlalchemy import event  # noqa: E402

from app.database import SessionLocal, engine  # noqa: E402


@event.listens_for(engine, "connect")
def _fk_on(dbapi_conn, _rec):
    dbapi_conn.execute("PRAGMA foreign_keys=ON")


from app import main as main_mod  # noqa: E402
from app.models import (Attempt, DestaqueTexto, ItemRevisao, Question,  # noqa: E402
                        RevisaoEspacada, Simulado, SimuladoQuestao, SourceFile)


OPTS = {"A": "alfa", "B": "beta", "C": "gama", "D": "delta", "E": "epsilon"}


def _q_parsed(num, statement):
    return {"number": num, "statement": statement, "options": dict(OPTS),
            "correct": "A", "explanation": "porque sim", "legal_basis": "",
            "subject": "Direito Constitucional", "topic": "Teste",
            "original_subject": "Direito Constitucional", "problems": []}


def _mock_extract(questions):
    def fake(text, path, suffix, permitir_ia=True):
        return ({"questions": questions, "found": len(questions)},
                "leitor automático", "")
    return fake


def _questao(db, record, num, statement):
    q = Question(owner_id=record.owner_id, source_file_id=record.id,
                 source_question_number=str(num), subject="Direito Constitucional",
                 topic="Teste", statement=statement,
                 option_a=OPTS["A"], option_b=OPTS["B"], option_c=OPTS["C"],
                 option_d=OPTS["D"], option_e=OPTS["E"], correct_option="A",
                 explanation="porque sim", answer_verified=True)
    db.add(q)
    db.flush()
    return q


def main():
    db = SessionLocal()
    record = SourceFile(owner_id="user:1", original_name="prova.pdf",
                        stored_path=f"{_tmp}/prova.pdf", mime_type="application/pdf",
                        sha256="a" * 64, extracted_text="texto")
    db.add(record)
    db.flush()

    q1 = _questao(db, record, 1, "Questão um sobre direitos fundamentais?")
    q2 = _questao(db, record, 2, "Questão dois que some no reprocesso?")
    q3 = _questao(db, record, 3, "Questão três sem histórico nenhum?")
    q5 = _questao(db, record, 5, "Questão cinco só com destaque, sem par?")
    # histórico: errou q1 (attempt+revisão) e q1+q2 estão num simulado
    att = Attempt(owner_id="user:1", question_id=q1.id, selected_option="B",
                  is_correct=False, elapsed_seconds=60)
    att2 = Attempt(owner_id="user:1", question_id=q2.id, selected_option="B",
                   is_correct=False, elapsed_seconds=30)
    rev = RevisaoEspacada(owner_id="user:1", question_id=q1.id, etapa=1,
                          vencimento=datetime.utcnow() + timedelta(days=3),
                          acertos_seguidos=1, erros=2)
    rev2 = RevisaoEspacada(owner_id="user:1", question_id=q2.id, etapa=0,
                           vencimento=datetime.utcnow() + timedelta(days=1), erros=1)
    sim = Simulado(owner_id="user:1", prazo_em=datetime.utcnow() + timedelta(hours=3))
    db.add_all([att, att2, rev, rev2, sim])
    db.flush()
    sq1 = SimuladoQuestao(simulado_id=sim.id, question_id=q1.id, ordem=1,
                          bloco="especificos", resposta="B")
    sq2 = SimuladoQuestao(simulado_id=sim.id, question_id=q2.id, ordem=2,
                          bloco="especificos", resposta="B")
    db.add_all([sq1, sq2])
    # item de revisão de erro + destaque também são histórico do aluno
    item = ItemRevisao(owner_id="user:1", tipo="erro", ref=str(q1.id),
                       titulo="Questão um", vencimento=datetime.utcnow())
    dest = DestaqueTexto(owner_id="user:1", client_id="d-q1",
                         scope=f"q:{q1.id}:enunciado", texto="direitos")
    dest5 = DestaqueTexto(owner_id="user:1", client_id="d-q5",
                          scope=f"q:{q5.id}:enunciado", texto="destaque")
    db.add_all([item, dest, dest5])
    db.commit()
    old_ids = (q1.id, q2.id, q3.id, q5.id)
    att_id, rev_id, sq1_id = att.id, rev.id, sq1.id

    # reprocesso: q1 volta igual (par), q2 some (sem par), q3 some sem
    # histórico, entra uma q4 nova
    main_mod.extract_questions = _mock_extract([
        _q_parsed(1, "Questão um sobre direitos fundamentais?"),
        _q_parsed(4, "Questão quatro novinha no reprocesso?"),
    ])
    try:
        out = main_mod.build_questions(db, record)
    except Exception as exc:
        raise AssertionError(f"REPROCESSAR QUEBROU: {type(exc).__name__}: {exc}") from exc
    assert out["new"] == 2, out

    novas = {q.statement: q for q in db.query(Question).filter_by(source_file_id=record.id).all()
             if not getattr(q, "arquivada", False)}
    nq1 = novas["Questão um sobre direitos fundamentais?"]
    assert nq1.id != old_ids[0]
    # histórico transferido para a nova equivalente
    assert db.get(Attempt, att_id).question_id == nq1.id, "attempt não transferiu"
    r = db.get(RevisaoEspacada, rev_id)
    assert r.question_id == nq1.id and r.etapa == 1 and r.erros == 2, "revisão não transferiu"
    s = db.get(SimuladoQuestao, sq1_id)
    assert s.question_id == nq1.id and s.resposta == "B", "simulado não transferiu"
    # sem par + com histórico: antiga arquivada, histórico íntegro
    antiga2 = db.get(Question, old_ids[1])
    assert antiga2 is not None and getattr(antiga2, "arquivada", False), \
        "questão sem par foi destruída em vez de arquivada"
    assert db.get(Attempt, att2.id).question_id == old_ids[1]
    assert db.get(RevisaoEspacada, rev2.id).question_id == old_ids[1]
    assert db.get(SimuladoQuestao, sq2.id).question_id == old_ids[1]
    # sem par e sem histórico: apagada
    assert db.get(Question, old_ids[2]) is None
    assert db.get(Question, old_ids[0]) is None
    # item de erro e destaque acompanham a questão nova equivalente
    assert db.get(ItemRevisao, item.id).ref == str(nq1.id)
    assert db.get(DestaqueTexto, dest.id).scope == f"q:{nq1.id}:enunciado"
    # sem par mas com destaque: arquivada, destaque intacto
    antiga5 = db.get(Question, old_ids[3])
    assert antiga5 is not None and getattr(antiga5, "arquivada", False)
    assert db.get(DestaqueTexto, dest5.id).scope == f"q:{old_ids[3]}:enunciado"

    # colisão de unique: já existe revisão do mesmo dono na questão-alvo
    # (outro arquivo) e o simulado já contém a questão-alvo
    outro = SourceFile(owner_id="user:1", original_name="outra.pdf",
                       stored_path=f"{_tmp}/outra.pdf", mime_type="application/pdf",
                       sha256="b" * 64, extracted_text="texto")
    db.add(outro)
    db.flush()
    alvo = _questao(db, outro, 1, "Questão alvo da colisão de unique?")
    rev_alvo = RevisaoEspacada(owner_id="user:1", question_id=alvo.id, etapa=3,
                               vencimento=datetime.utcnow() + timedelta(days=15),
                               acertos_seguidos=3, erros=0)
    sq_alvo = SimuladoQuestao(simulado_id=sim.id, question_id=alvo.id, ordem=3,
                              bloco="especificos")
    db.add_all([rev_alvo, sq_alvo])
    # arquivo reprocessado tem a mesma questão (duplicada do alvo) com histórico
    rec2 = SourceFile(owner_id="user:1", original_name="dup.pdf",
                      stored_path=f"{_tmp}/dup.pdf", mime_type="application/pdf",
                      sha256="c" * 64, extracted_text="texto")
    db.add(rec2)
    db.flush()
    qdup = _questao(db, rec2, 1, "Questão alvo da colisão de unique?")
    att_dup = Attempt(owner_id="user:1", question_id=qdup.id, selected_option="B",
                      is_correct=False)
    rev_dup = RevisaoEspacada(owner_id="user:1", question_id=qdup.id, etapa=0,
                              vencimento=datetime.utcnow() + timedelta(days=1), erros=1)
    sq_dup = SimuladoQuestao(simulado_id=sim.id, question_id=qdup.id, ordem=4,
                             bloco="especificos", resposta="B", acertou=False)
    db.add_all([att_dup, rev_dup, sq_dup])
    db.commit()
    main_mod.extract_questions = _mock_extract(
        [_q_parsed(1, "Questão alvo da colisão de unique?")])
    try:
        main_mod.build_questions(db, rec2)
    except Exception as exc:
        raise AssertionError(f"COLISÃO QUEBROU: {type(exc).__name__}: {exc}") from exc
    # uma revisão só por dono+questão, a mais avançada, erros somados
    revs = db.query(RevisaoEspacada).filter_by(owner_id="user:1", question_id=alvo.id).all()
    assert len(revs) == 1 and revs[0].etapa == 3 and revs[0].erros == 1, \
        [(x.etapa, x.erros) for x in revs]
    # simulado sem duplicar a questão; resposta antiga preservada
    sqs = db.query(SimuladoQuestao).filter_by(simulado_id=sim.id, question_id=alvo.id).all()
    assert len(sqs) == 1 and sqs[0].resposta == "B", [(x.ordem, x.resposta) for x in sqs]
    assert db.get(Attempt, att_dup.id).question_id == alvo.id

    # transação: falha no meio não deixa acervo pela metade
    antes = {q.id for q in db.query(Question).filter_by(source_file_id=record.id).all()}
    main_mod.extract_questions = _mock_extract([
        _q_parsed(1, "Questão um sobre direitos fundamentais?"),
        _q_parsed(9, "Questão que explode no meio do caminho?"),
    ])
    original_motivos = main_mod.saneamento.motivos
    chamadas = {"n": 0}

    def motivos_explode(q):
        chamadas["n"] += 1
        if chamadas["n"] == 2:
            raise RuntimeError("falha simulada no meio")
        return original_motivos(q)

    main_mod.saneamento.motivos = motivos_explode
    try:
        main_mod.build_questions(db, record)
        raise AssertionError("falha simulada não propagou")
    except RuntimeError:
        db.rollback()
    finally:
        main_mod.saneamento.motivos = original_motivos
    depois = {q.id for q in db.query(Question).filter_by(source_file_id=record.id).all()}
    assert antes == depois, f"transação vazou: antes={antes} depois={depois}"

    print("P0.3 OK: reprocessar transfere revisão/simulado/attempt, arquiva sem par, "
          "colisão de unique resolvida, transação íntegra")


if __name__ == "__main__":
    main()
