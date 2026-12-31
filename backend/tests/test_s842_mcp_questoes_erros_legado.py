import os, sys, types
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
# Stubs minimos da arvore parcial (idem S-830): banco e
# sessoes_estudo nao vieram na copia; as ferramentas testadas
# so usam owners_visiveis deles.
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
try:
    from app.services import sessoes_estudo  # noqa: F401
except ImportError:
    _sess = types.ModuleType("app.services.sessoes_estudo")
    _sess.DURACAO_MAX_SEGUNDOS = 12 * 60 * 60
    _sess._segundos_legado = lambda v: v if isinstance(v, int) else 0
    # resumo idem stub do S-818 (Hoje do cockpit usa, se este
    # stub for o primeiro instalado na arvore parcial)
    _sess.resumo = lambda db, dono, tz_offset_minutos=0, agora=None: {
        "segundos_semana": 0, "minutos_hoje": 0,
        "minutos_semana": 0, "em_andamento": False}
    sys.modules["app.services.sessoes_estudo"] = _sess
    import app.services as _pkg
    _pkg.sessoes_estudo = _sess
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import Attempt, Question, User
from app import mcp_connector as mcp

def nova_db():
    eng = create_engine("sqlite://")
    Base.metadata.create_all(
        eng, tables=[User.__table__, Question.__table__,
                     Attempt.__table__])
    db = sessionmaker(bind=eng)()
    u = User(email="dono@exemplo.com", name="Teste",
             password_hash="x", email_verificado=True)
    db.add(u); db.commit(); db.refresh(u)
    q = Question(owner_id="user:1", subject="Direito Constitucional",
                 topic="Fundamentos",
                 statement="Enunciado longo o bastante para responder?",
                 option_a="a", option_b="b", option_c="c", option_d="d",
                 option_e="e", correct_option="A", needs_review=False,
                 arquivada=False, answer_verified=True)
    db.add(q); db.commit(); db.refresh(q); qid = q.id
    # created_at legado ilegivel na questao e legivel em BLOB na
    # tentativa (padrao S-744): as ferramentas carregavam
    # Question/Attempt inteiros e estouravam no processor
    # DateTime -- questoes_buscar/erros_recentes 500 para sempre.
    db.execute(text("UPDATE questions SET created_at='lixo'"))
    db.execute(text(
        "INSERT INTO attempts (owner_id, client_id, question_id, "
        "selected_option, is_correct, elapsed_seconds, timed_out, "
        "created_at) VALUES ('user:1', NULL, :q, 'B', 0, 60, 0, "
        "CAST('2026-12-30 10:00:00' AS BLOB))"), {"q": q.id})
    db.commit(); db.expunge(q)
    return db, u, qid

def test_ferramentas_questoes_e_erros_com_created_at_legado():
    db, u, qid = nova_db()
    r = mcp._ferramenta_questoes(
        db, u, {"limite": 10, "incluir_gabarito": True})
    assert r["total_retornado"] == 1, r
    assert r["questoes"][0]["id"] == qid, r
    assert r["questoes"][0]["gabarito"] == "A", r
    e = mcp._ferramenta_erros(db, u, {"limite": 10})
    assert len(e["erros"]) == 1, e
    assert e["erros"][0]["quando"] == "2026-12-30T10:00:00Z", e
    assert e["erros"][0]["gabarito"] == "A", e
    # Leitura nao apaga nem reescreve o dado legado.
    assert not db.dirty
    db.commit()
    assert db.execute(text(
        "SELECT created_at FROM questions")).scalar() == "lixo"
