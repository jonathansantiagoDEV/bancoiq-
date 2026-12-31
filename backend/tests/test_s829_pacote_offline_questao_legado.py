import os, sys, types
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
# Idem test_s807: stub minimo do banco na arvore parcial.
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
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import Attempt, ItemRevisao, Question, RevisaoEspacada
from app.services import offline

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
                 arquivada=False, answer_verified=True, nivel="medio")
    db.add(q); db.commit()
    # created_at legado ilegivel/BLOB na questao (padrao S-744).
    db.execute(text(f"UPDATE questions SET created_at={created_sql}"))
    db.commit(); db.expunge_all()
    return db

def test_pacote_nao_500_com_created_at_legado_da_questao():
    # S-807 saneou o sync, mas montar_pacote carregava a Question
    # inteira: uma linha legada com created_at ilegivel derrubava
    # o pacote offline inteiro (500) e nada baixava p/ o aparelho,
    # mesmo com a questao respondivel e fora da Curadoria.
    for created_sql in ("'lixo'", "CAST('lixo' AS BLOB)"):
        db = nova_db(created_sql)
        r = offline.montar_pacote(db, "user:1")
        assert r["total"] == 1, r
        assert r["questoes"][0]["correct_option"] == "A", r
        assert r["excluidas_invalidas"] == 0, r
