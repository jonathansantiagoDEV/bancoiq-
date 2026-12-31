import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import (Attempt, Question, RevisaoEspacada, Simulado,
                        SimuladoQuestao)
from app.services import simulado as simulado_svc

def nova_db():
    eng = create_engine("sqlite://")
    Base.metadata.create_all(
        eng, tables=[Question.__table__, Attempt.__table__,
                     RevisaoEspacada.__table__, Simulado.__table__,
                     SimuladoQuestao.__table__])
    db = sessionmaker(bind=eng)()
    # Entregue com iniciado legivel, prazo em BLOB legivel e
    # entregue_em ilegivel (padrao S-744); outro com as tres
    # datas ilegiveis. Nenhum pode derrubar o historico.
    db.execute(text(
        "INSERT INTO simulados (owner_id, status, iniciado_em, "
        "prazo_em, entregue_em, duracao_segundos, tempo_esgotado, "
        "total_gerais, total_especificos, nota, nota_maxima, "
        "composicao) VALUES "
        "('user:1', 'entregue', '2026-12-30 09:00:00', "
        "CAST('2026-12-30 12:00:00' AS BLOB), 'lixo', 10800, 0, "
        "1, 0, 1, 1, '{}'), "
        "('user:1', 'entregue', 'lixo', 'lixo', "
        "CAST('lixo' AS BLOB), 10800, 0, 1, 0, 0, 1, '{}')"))
    db.commit(); db.expunge_all()
    return db

def test_historico_nao_500_com_datas_legadas_do_simulado():
    # S-819 saneou a questao, mas historico carregava o Simulado
    # inteiro: iniciado/prazo/entregue legados ilegiveis
    # estouravam no processor DateTime e o historico respondia
    # 500 para sempre. Data legivel (mesmo em BLOB) vale a data;
    # ilegivel vale None, sem inventar data.
    db = nova_db()
    r = simulado_svc.historico(db, "user:1")
    assert len(r) == 2, r
    por_id = {s["id"]: s for s in r}
    primeiro, segundo = por_id[1], por_id[2]
    assert primeiro["iniciado_em"] == "2026-12-30T09:00:00Z", primeiro
    assert primeiro["prazo_em"] == "2026-12-30T12:00:00Z", primeiro
    assert primeiro["entregue_em"] is None, primeiro
    assert segundo["iniciado_em"] is None, segundo
    assert segundo["prazo_em"] is None, segundo
    assert segundo["entregue_em"] is None, segundo
    # Leitura nao apaga nem reescreve o dado legado.
    assert not db.dirty
    db.commit()
    assert db.execute(text(
        "SELECT entregue_em FROM simulados WHERE id=1")
    ).scalar() == "lixo"
