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
    # Residuo do S-841: atual()/historico() ja leem as datas pelo
    # CAST, mas _simulado_do_dono (main.py: GET /simulados/{id},
    # responder, entregar, abandonar) carregava o Simulado inteiro
    # -- data legada ilegivel/BLOB derrubava as quatro rotas com
    # 500, inclusive abandonar a prova quebrada.
    db.execute(text(
        "INSERT INTO simulados (owner_id, status, iniciado_em, "
        "prazo_em, entregue_em, duracao_segundos, tempo_esgotado, "
        "total_gerais, total_especificos, nota_maxima, composicao) "
        "VALUES "
        "('user:1', 'em_andamento', "
        "CAST('2026-12-31 09:00:00' AS BLOB), "
        "CAST('2026-12-31 12:00:00' AS BLOB), 'lixo', 10800, 0, "
        "1, 0, 1, '{}'), "
        "('user:1', 'entregue', 'lixo', 'lixo', "
        "CAST('lixo' AS BLOB), 10800, 0, 1, 0, 1, '{}')"))
    db.commit(); db.expunge_all()
    return db

def test_simulado_por_id_nao_500_com_datas_legadas():
    db = nova_db()
    s = simulado_svc.do_dono(db, 1, "user:1")
    assert s is not None and s.id == 1, s
    r = simulado_svc.resumo(db, s, agora=AGORA)
    assert r["iniciado_em"] == "2026-12-31T09:00:00Z", r
    assert r["prazo_em"] == "2026-12-31T12:00:00Z", r
    assert r["entregue_em"] is None, r
    assert r["restante_segundos"] == 5400, r
    # Todas as datas ilegiveis: carrega igual, sem inventar data.
    s2 = simulado_svc.do_dono(db, 2, "user:1")
    assert s2 is not None and s2.id == 2, s2
    r2 = simulado_svc.resumo(db, s2, agora=AGORA)
    assert r2["iniciado_em"] is None and r2["prazo_em"] is None, r2
    assert r2["entregue_em"] is None, r2
    # Dono errado continua nao achando (404 na rota).
    assert simulado_svc.do_dono(db, 1, "user:2") is None
    # Leitura nao apaga nem reescreve o dado legado.
    assert not db.dirty
    db.commit()
    assert db.execute(text(
        "SELECT entregue_em FROM simulados WHERE id=1")).scalar() \
        == "lixo"
    assert db.execute(text(
        "SELECT iniciado_em FROM simulados WHERE id=2")).scalar() \
        == "lixo"
