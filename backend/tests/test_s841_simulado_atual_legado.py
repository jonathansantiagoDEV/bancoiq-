import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from datetime import datetime
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import Attempt, Question, RevisaoEspacada, Simulado, SimuladoQuestao
from app.services import simulado as simulado_svc

AGORA = datetime(2026, 12, 31, 10, 30)

def nova_db():
    eng = create_engine("sqlite://")
    Base.metadata.create_all(
        eng, tables=[Question.__table__, Attempt.__table__,
                     RevisaoEspacada.__table__, Simulado.__table__,
                     SimuladoQuestao.__table__])
    db = sessionmaker(bind=eng)()
    # Orfao antigo com as tres datas ilegiveis + atual com
    # iniciado/prazo legiveis em BLOB e entregue_em ilegivel
    # (padrao S-744). S-831 saneou o historico, mas atual()
    # carregava o Simulado inteiro: 500 em /simulados/atual e
    # nem criar novo saia (criar chama atual).
    db.execute(text(
        "INSERT INTO simulados (owner_id, status, iniciado_em, "
        "prazo_em, entregue_em, duracao_segundos, tempo_esgotado, "
        "total_gerais, total_especificos, nota_maxima, composicao) "
        "VALUES "
        "('user:1', 'em_andamento', 'lixo', 'lixo', "
        "CAST('lixo' AS BLOB), 10800, 0, 1, 0, 1, '{}'), "
        "('user:1', 'em_andamento', "
        "CAST('2026-12-31 09:00:00' AS BLOB), "
        "CAST('2026-12-31 12:00:00' AS BLOB), 'lixo', 10800, 0, "
        "1, 0, 1, '{}')"))
    db.commit(); db.expunge_all()
    return db

def test_atual_nao_500_com_datas_legadas():
    db = nova_db()
    s = simulado_svc.atual(db, "user:1", agora=AGORA)
    assert s is not None and s.id == 2, s
    r = simulado_svc.resumo(db, s, agora=AGORA)
    assert r["iniciado_em"] == "2026-12-31T09:00:00Z", r
    assert r["prazo_em"] == "2026-12-31T12:00:00Z", r
    assert r["entregue_em"] is None, r
    assert r["restante_segundos"] == 5400, r
    # Orfao fechou abandonado (S-252) sem apagar o dado legado.
    assert db.execute(text(
        "SELECT status FROM simulados WHERE id=1")).scalar() \
        == "abandonado"
    assert db.execute(text(
        "SELECT prazo_em FROM simulados WHERE id=1")).scalar() \
        == "lixo"
    assert db.execute(text(
        "SELECT entregue_em FROM simulados WHERE id=2")).scalar() \
        == "lixo"
