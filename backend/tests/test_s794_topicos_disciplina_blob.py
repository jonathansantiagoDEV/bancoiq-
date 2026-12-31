import os, sys, types
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
# A arvore parcial desta rodada nao traz services/banco.py; no repo
# completo ele existe e e usado como esta. Stub minimo so p/ importar
# o cockpit aqui (owners = so o dono, sem acervo compartilhado).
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
from app.models import Attempt, Question, RevisaoEspacada, User
from app.services import cockpit

def test_disciplina_e_topico_blob_contam_na_materia_certa():
    # subject/topic legados em BLOB (coluna antiga sem tipo forte,
    # padrao S-744) chegavam bytes em _dados_topicos, que nao
    # saneava antes de corrigir_disciplina: a questao caia em
    # "A classificar" e sumia da contagem da materia dela no
    # cockpit/Hoje, mesmo com o texto legivel gravado.
    eng = create_engine("sqlite://")
    Base.metadata.create_all(
        eng, tables=[User.__table__, Question.__table__,
                     Attempt.__table__, RevisaoEspacada.__table__])
    db = sessionmaker(bind=eng)()
    q = Question(owner_id="user:1", subject="Direito Constitucional",
                 topic="Fundamentos",
                 statement="Enunciado longo o bastante para responder?",
                 option_a="a", option_b="b", option_c="c", option_d="d",
                 option_e="e", correct_option="A", needs_review=False,
                 arquivada=False, answer_verified=True)
    db.add(q); db.commit()
    db.execute(text("UPDATE questions SET subject=CAST(subject AS BLOB), "
                    "topic=CAST(topic AS BLOB)"))
    db.commit(); db.expunge_all()
    assert db.execute(text(
        "SELECT typeof(subject), typeof(topic) FROM questions")
    ).fetchone() == ("blob", "blob")
    r = cockpit.listar_topicos(db, "user:1",
                               agora=datetime(2026, 12, 31, 12))
    assert [(t["disciplina"], t["topico"], t["questoes"])
            for t in r["topicos"]] == [
        ("Direito Constitucional", "Fundamentos", 1)], r
    assert r["resumo"]["questoes_sem_topico"] == 0, r
