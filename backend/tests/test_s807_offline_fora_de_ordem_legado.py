import os, sys, types
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
# Idem test_s806: stub minimo do banco na arvore parcial.
try:
    from app.services import banco  # noqa: F401
except ImportError:
    _banco = types.ModuleType("app.services.banco")
    _banco.owners_visiveis = lambda db, dono: [dono]
    _banco.chave_enunciado = lambda statement: ""
    _banco.acervo_visivel = lambda db, dono: True
    sys.modules["app.services.banco"] = _banco
    import app.services as _pkg
    _pkg.banco = _banco
from datetime import datetime
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import Attempt, ItemRevisao, Question, RevisaoEspacada
from app.services import offline

AGORA = datetime(2026, 12, 31, 12)

def nova_db(created_sql):
    eng = create_engine("sqlite://")
    Base.metadata.create_all(
        eng, tables=[Question.__table__, Attempt.__table__,
                     RevisaoEspacada.__table__, ItemRevisao.__table__])
    db = sessionmaker(bind=eng)()
    q = Question(owner_id="user:1", subject="Direito Constitucional",
                 topic="Fundamentos",
                 statement="Enunciado longo o bastante para responder?",
                 option_a="a", option_b="b", option_c="c", option_d="d",
                 option_e="e", correct_option="A", needs_review=False,
                 arquivada=False, answer_verified=True)
    db.add(q); db.commit(); db.refresh(q); qid = q.id
    db.execute(text(
        "INSERT INTO attempts (owner_id, client_id, question_id, "
        "selected_option, is_correct, elapsed_seconds, timed_out, "
        f"created_at) VALUES ('user:1', NULL, :q, 'A', 1, 10, 0, "
        f"{created_sql})"), {"q": qid})
    db.commit(); db.expunge_all()
    return db, qid

def test_tentativa_legada_sem_data_provavel_nao_derruba_o_sync():
    # A guarda fora_de_ordem (S-247) comparava created_at cru no
    # SQL e carregava a tentativa inteira: created_at legado em
    # BLOB passado ou texto ilegivel ordena acima da data no SQL,
    # casava como "posterior" e o load estourava no processor
    # DateTime -- o lote offline inteiro respondia 500 e a
    # resposta do aluno nao subia. Sem data provavel, a tentativa
    # antiga nao prova ser posterior: a resposta nova sincroniza
    # e alimenta a revisao.
    for created_sql in ("CAST('2020-01-01 00:00:00' AS BLOB)", "'lixo'"):
        db, qid = nova_db(created_sql)
        r = offline.registrar_resposta(
            db, "user:1",
            {"client_id": "resp-teste-123", "question_id": qid,
             "selected_option": "B",
             "respondido_em": AGORA.isoformat()},
            agora=AGORA)
        db.commit()
        assert r["status"] == "sincronizada", r
        assert r["fora_de_ordem"] is False, r
        assert r["revisao"] is not None, r
        assert db.query(RevisaoEspacada).count() == 1

def test_retry_e_questao_com_created_at_ilegivel_nao_500():
    # Mesma classe no mesmo caminho: a tentativa ja sincronizada
    # (retry duplicado) e a questao eram carregadas inteiras, e
    # created_at legado ilegivel de qualquer uma estourava o sync.
    db, qid = nova_db("'lixo'")
    db.execute(text(
        "UPDATE attempts SET client_id='resp-teste-123', "
        "is_correct=0"))
    db.execute(text("UPDATE questions SET created_at='lixo'"))
    db.commit(); db.expunge_all()
    r = offline.registrar_resposta(
        db, "user:1",
        {"client_id": "resp-teste-123", "question_id": qid,
         "selected_option": "B", "respondido_em": AGORA.isoformat()},
        agora=AGORA)
    assert r["status"] == "duplicada", r
    r2 = offline.registrar_resposta(
        db, "user:1",
        {"client_id": "resp-teste-456", "question_id": qid,
         "selected_option": "B", "respondido_em": AGORA.isoformat()},
        agora=AGORA)
    db.commit()
    assert r2["status"] == "sincronizada", r2
