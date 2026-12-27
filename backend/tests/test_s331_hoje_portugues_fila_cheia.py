"""S-331: Hoje cortava o Portugues de manutencao (7o item) com
itens[:6] mesmo com o total abaixo da meta: 3 revisoes + grifos +
topico fraco + cronograma enchiam os 6 lugares. Correcao: fila
inteira ao _fechar_fila, que ja fecha na meta da conta.
"""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models import Attempt, Base, ItemRevisao, Question, RevisaoEspacada
from app.services import cockpit

T0 = datetime(2026, 12, 28, 15, 0)  # segunda
DONO = "aluno:s331"


def _questao(db, disciplina, topico, n):
    q = Question(owner_id=DONO, subject=disciplina, topic=topico,
                 statement=f"Questao {n} com enunciado longo o bastante",
                 option_a="a", option_b="b", option_c="c", option_d="d",
                 option_e="e", correct_option="A")
    db.add(q)
    db.flush()
    return q


def test_portugues_entra_com_fila_cheia_abaixo_da_meta():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    # 3 topicos com revisao vencida
    for i, topico in enumerate(
            ("Atos Administrativos", "Licitações", "Contratos"), start=1):
        q = _questao(db, "Direito Administrativo", topico, i)
        db.add(RevisaoEspacada(
            owner_id=DONO, question_id=q.id, etapa=0, erros=1,
            vencimento=T0 - timedelta(days=1), concluida=False,
            criado_em=T0, atualizado_em=T0))
    # grifo vencido
    db.add(ItemRevisao(
        owner_id=DONO, tipo="grifo", ref="g1", titulo="Grifo",
        disciplina="Direito Constitucional", topico="Direitos",
        etapa=0, vencimento=T0 - timedelta(days=1), concluido=False,
        criado_em=T0, atualizado_em=T0))
    # topico fraco: 5 tentativas, 2 acertos, sem revisao vencida
    qf = _questao(db, "Direito Constitucional", "Controle", 10)
    for ok in (True, True, False, False, False):
        db.add(Attempt(owner_id=DONO, question_id=qf.id, is_correct=ok,
                       elapsed_seconds=10, created_at=T0))
    # cronograma do dia + portugues de manutencao
    _questao(db, "Direito Constitucional", "Poderes", 20)
    _questao(db, "Língua Portuguesa", "Crase", 21)
    db.commit()
    out = cockpit.hoje(db, DONO, agora=T0, preset="dpe-pb",
                       disciplina_do_dia="Direito Constitucional")
    tipos = [i["tipo"] for i in out["itens"]]
    assert "portugues" in tipos, out["itens"]
    assert out["total_estimado"] <= 180, out
