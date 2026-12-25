"""S-011: proxima_revisao do topico (cockpit) e a proxima FUTURA, igual
a fila de revisao (revisao.fila proxima), nao a vencida mais antiga.

Antes: _dados_topicos tomava o menor vencimento ativo, inclusive
passado — o detalhe do topico mostrava "Proxima revisao: <data
passada>" ao lado de "N vencidas", contradizendo a tela de Revisoes
("nada vencido hoje, proxima em <futura>"). Fila item 3: "Revisoes
proxima x nada agendado".
"""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models import Base, Question, RevisaoEspacada
from app.services import cockpit, revisao

AGORA = datetime(2026, 12, 22, 12, 0, 0)


def _db(vencimentos):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    for i, venc in enumerate(vencimentos):
        q = Question(owner_id="dono", subject="Direito Administrativo",
                     topic="Atos", correct_option="A", option_a="certa", nivel="medio",
                     statement=f"Questao {i} de administrativo")
        db.add(q)
        db.flush()
        db.add(RevisaoEspacada(owner_id="dono", question_id=q.id, etapa=0,
                               vencimento=venc, erros=1, concluida=False))
    db.commit()
    return db


def _topico(db):
    dados = cockpit.listar_topicos(db, "dono", agora=AGORA)
    assert dados["topicos"], dados
    return dados["topicos"][0]


def test_proxima_e_futura_nao_a_vencida():
    db = _db([AGORA - timedelta(days=3), AGORA + timedelta(days=2),
              AGORA + timedelta(days=7)])
    t = _topico(db)
    assert t["revisao_vencidas"] == 1, t
    assert t["proxima_revisao"] == (AGORA + timedelta(days=2)).isoformat() + "Z", t
    # mesma semantica da fila de revisao
    fila = revisao.fila(db, "dono", agora=AGORA)
    assert fila["proxima"] == (AGORA + timedelta(days=2)).isoformat(), fila
    print("test_proxima_e_futura_nao_a_vencida OK")


def test_so_vencidas_proxima_none():
    db = _db([AGORA - timedelta(days=1)])
    t = _topico(db)
    assert t["revisao_vencidas"] == 1, t
    assert t["proxima_revisao"] is None, t
    print("test_so_vencidas_proxima_none OK")


if __name__ == "__main__":
    test_proxima_e_futura_nao_a_vencida()
    test_so_vencidas_proxima_none()
