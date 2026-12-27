"""S-320: etapa legada negativa avancava com +=1 e
INTERVALOS[etapa] indexava do fim (15 dias): card de erro
(ItemRevisao) em registrar_acerto/concluir_item/_item_out e fila
(RevisaoEspacada) em registrar_resultado. S-302 clampou as
leituras da fila; o avanco e o card ficaram. Base clampada em 0
antes de avancar: etapa -2 vencida + acerto -> etapa 1 (3 dias).
"""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models import Base, ItemRevisao, Question, RevisaoEspacada
from app.services import cockpit, revisao

AGORA = datetime(2026, 12, 27, 12, 0, 0)
DONO = "aluno:s320"


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def test_card_etapa_negativa_avanca_da_base():
    db = _db()
    item = ItemRevisao(owner_id=DONO, tipo="erro", ref="1",
                       titulo="Questao", disciplina="X", topico="Y",
                       etapa=-2, vencimento=AGORA - timedelta(days=1),
                       concluido=False, criado_em=AGORA)
    db.add(item)
    db.commit()
    # leitura nao indexa do fim
    assert cockpit._item_out(item)["intervalo_dias"] == 1
    cockpit.registrar_acerto(db, DONO, 1, agora=AGORA)
    db.commit()
    assert item.etapa == 1, item.etapa
    assert item.vencimento == AGORA + timedelta(days=3), item.vencimento
    assert not item.concluido


def test_concluir_item_etapa_negativa_avanca_da_base():
    db = _db()
    item = ItemRevisao(owner_id=DONO, tipo="grifo", ref="g1",
                       titulo="Grifo", disciplina="X", topico="Y",
                       etapa=-5, vencimento=AGORA, concluido=False,
                       criado_em=AGORA)
    db.add(item)
    db.commit()
    out = cockpit.concluir_item(db, DONO, item.id, agora=AGORA)
    assert out["etapa"] == 1, out
    assert out["intervalo_dias"] == 3, out


def test_fila_etapa_negativa_avanca_da_base():
    db = _db()
    q = Question(owner_id=DONO, subject="Direito Constitucional",
                 topic="X", nivel="medio", statement="Questao?",
                 option_a="a", option_b="b", option_c="c",
                 option_d="d", option_e="e", correct_option="A",
                 answer_verified=True)
    db.add(q)
    db.flush()
    db.add(RevisaoEspacada(owner_id=DONO, question_id=q.id, etapa=-2,
                           vencimento=AGORA - timedelta(days=1)))
    db.commit()
    r = revisao.registrar_resultado(db, DONO, q.id, True, agora=AGORA)
    assert r["etapa"] == 1, r
    assert r["intervalo_dias"] == 3, r
