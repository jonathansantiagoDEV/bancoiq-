import os, sys, types
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
# Idem test_s806/test_s807: stub minimo do banco (e das sessoes de
# estudo, so p/ o Hoje) na arvore parcial desta rodada.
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
    _sessoes = types.ModuleType("app.services.sessoes_estudo")
    _sessoes.resumo = lambda db, dono, tz_offset_minutos=0, agora=None: {
        "segundos_semana": 0, "minutos_hoje": 0,
        "minutos_semana": 0, "em_andamento": False}
    sys.modules["app.services.sessoes_estudo"] = _sessoes
    import app.services as _pkg
    _pkg.sessoes_estudo = _sessoes
from datetime import datetime
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import Attempt, ItemRevisao, Question, RevisaoEspacada, User
from app.services import cockpit

AGORA = datetime(2026, 12, 31, 12)

def nova_db():
    eng = create_engine("sqlite://")
    Base.metadata.create_all(
        eng, tables=[User.__table__, Question.__table__,
                     Attempt.__table__, RevisaoEspacada.__table__,
                     ItemRevisao.__table__])
    db = sessionmaker(bind=eng)()
    q = Question(owner_id="user:1", subject="Direito Constitucional",
                 topic="Fundamentos",
                 statement="Enunciado longo o bastante para responder?",
                 option_a="a", option_b="b", option_c="c", option_d="d",
                 option_e="e", correct_option="A", needs_review=False,
                 arquivada=False, answer_verified=True)
    db.add(q); db.commit(); db.refresh(q)
    # Acerto de hoje (15h UTC = 12h local), erro com created_at
    # ilegivel e erro antigo em BLOB legivel (padrao S-744).
    db.execute(text(
        "INSERT INTO attempts (owner_id, client_id, question_id, "
        "selected_option, is_correct, elapsed_seconds, timed_out, "
        "created_at) VALUES "
        "('user:1', NULL, :q, 'A', 1, 60, 0, '2026-12-31 15:00:00'), "
        "('user:1', NULL, :q, 'B', 0, 60, 0, 'lixo'), "
        "('user:1', NULL, :q, 'B', 0, 60, 0, "
        "CAST('2026-12-29 10:00:00' AS BLOB))"), {"q": q.id})
    db.commit(); db.expunge_all()
    return db

def test_topicos_nao_500_e_ultima_pratica_e_a_data_valida():
    # _dados_topicos fazia func.max(created_at) cru: o maximo
    # ilegivel estourava no processor DateTime e topicos/Hoje
    # respondiam 500 p/ sempre. Sem data provavel, a tentativa
    # conta no total mas nao vira ultima pratica; data legivel
    # em BLOB vale a data (sem esconder a mais recente valida).
    db = nova_db()
    r = cockpit.listar_topicos(db, "user:1", agora=AGORA)
    assert len(r["topicos"]) == 1, r
    topico = r["topicos"][0]
    assert topico["tentativas"] == 3, topico
    assert topico["acertos"] == 1 and topico["erros"] == 2, topico
    assert topico["ultima_pratica"].startswith("2026-12-31T15:00"), topico

def test_hoje_nao_500_e_conta_so_a_tentativa_de_hoje():
    # Mesma classe nos indicadores do Hoje: created_at cru na
    # consulta estourava igual. So a tentativa com data provavel
    # de hoje conta em questoes_hoje.
    db = nova_db()
    r = cockpit.hoje(db, "user:1", agora=AGORA)
    assert r["indicadores"]["tentativas"] == 3, r["indicadores"]
    assert r["indicadores"]["questoes_hoje"] == 1, r["indicadores"]
