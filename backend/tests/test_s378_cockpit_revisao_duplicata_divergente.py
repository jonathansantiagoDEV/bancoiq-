"""S-378: revisao nas duas copias (pessoal + base, S-343) com
estados divergentes — uma concluida, outra ativa/vencida — e a
contagem do topico dependia da ordem das linhas no banco (query
sem order_by, dedupe ficava com a primeira que viesse).

Errar nas duas copias cria duas linhas de RevisaoEspacada (unique
por question_id); acertar vencida numa conclui so ela. A fila de
revisao conta a copia ativa/vencida, entao o topico dizer
0 vencidas/1 concluida divergia da fila e do score.
Correcao: ativa (nao concluida) sempre vence a concluida no
dedupe; entre ativas, a de vencimento mais antigo.
"""
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import BancoUsuario, Base, Question, RevisaoEspacada  # noqa: E402
from app.services import cockpit  # noqa: E402

AGORA = datetime(2026, 12, 28, 12, 0)


def _db(concluida_primeiro: bool):
    e = create_engine("sqlite://")
    Base.metadata.create_all(e)
    db = sessionmaker(bind=e)()
    db.add(BancoUsuario(owner_id="user:1", base_ativada=True))
    comum = dict(subject="Direito Constitucional",
                 topic="Direitos fundamentais", nivel="medio",
                 needs_review=False, arquivada=False)
    pessoal = Question(owner_id="user:1",
                       statement="Qual o prazo da LAI?", **comum)
    base = Question(owner_id="local-dev",
                    statement="qual o prazo da lai", **comum)
    db.add_all([pessoal, base])
    db.flush()
    concluida = RevisaoEspacada(
        owner_id="user:1", question_id=pessoal.id, etapa=3,
        vencimento=AGORA - timedelta(days=30), concluida=True)
    ativa = RevisaoEspacada(
        owner_id="user:1", question_id=base.id, etapa=0,
        vencimento=AGORA - timedelta(days=1), concluida=False)
    db.add_all([concluida, ativa] if concluida_primeiro
               else [ativa, concluida])
    db.commit()
    return db


def _topico(db):
    dados = cockpit._dados_topicos(db, "user:1", AGORA)
    assert len(dados) == 1, dados
    return next(iter(dados.values()))


def test_ativa_vencida_vence_concluida_em_qualquer_ordem():
    for concluida_primeiro in (True, False):
        t = _topico(_db(concluida_primeiro))
        assert t["revisao_ativas"] == 1, (concluida_primeiro, t)
        assert t["revisao_vencidas"] == 1, (concluida_primeiro, t)
        assert t["revisao_concluidas"] == 0, (concluida_primeiro, t)


if __name__ == "__main__":
    test_ativa_vencida_vence_concluida_em_qualquer_ordem()
    print("S-378 OK")
