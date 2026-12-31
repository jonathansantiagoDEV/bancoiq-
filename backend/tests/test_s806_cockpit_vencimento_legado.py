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

def nova_db(vencimento_sql):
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
    db.add(q); db.commit(); db.refresh(q)
    db.execute(text(
        "INSERT INTO revisao_espacada (owner_id, question_id, etapa, "
        "vencimento, acertos_seguidos, erros, concluida, criado_em, "
        f"atualizado_em) VALUES ('user:1', :q, 0, {vencimento_sql}, "
        "0, 1, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"), {"q": q.id})
    db.commit(); db.expunge_all()
    return db

def test_vencimento_ilegivel_nao_derruba_os_topicos():
    # S-768 saneou a fila de revisao, mas _dados_topicos lia o
    # vencimento cru: texto ilegivel/BLOB estourava no processor
    # DateTime e listar_topicos/Hoje respondiam 500 para sempre.
    # Sem vencimento provavel, a revisao conta ativa (padrao da
    # fila: vencida), sem inventar proxima revisao.
    for vencimento_sql in ("'lixo'", "CAST('lixo' AS BLOB)"):
        db = nova_db(vencimento_sql)
        r = cockpit.listar_topicos(db, "user:1",
                                   agora=datetime(2026, 12, 31, 12))
        assert len(r["topicos"]) == 1, r
        topico = r["topicos"][0]
        assert topico["revisao_ativas"] == 1, topico
        assert topico["proxima_revisao"] is None, topico

def test_vencimento_texto_parseavel_vale_a_data_nos_topicos():
    db = nova_db("'2027-01-15 00:00:00'")
    r = cockpit.listar_topicos(db, "user:1",
                               agora=datetime(2026, 12, 31, 12))
    topico = r["topicos"][0]
    assert topico["revisao_ativas"] == 1, topico
    assert topico["revisao_vencidas"] == 0, topico
    assert topico["proxima_revisao"].startswith("2027-01-15"), topico
