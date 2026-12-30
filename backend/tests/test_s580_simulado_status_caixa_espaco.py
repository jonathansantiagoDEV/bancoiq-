"""S-580: simulado legado com status com caixa/espaco
(" Em_Andamento " / " Entregue ", gravado por cliente antigo)
sumia da prova: atual nao achava a aberta (criar abria outra),
restante zerava, detalhe da entregue nao revelava resultado,
entregar de novo duplicava tentativas e o historico nao listava.
S-571 cobriu o status da sessao e S-545 o bloco do simulado —
o status do simulado ficou.

Status normaliza caixa/espaco na leitura e na busca (padrao
S-571), sem apagar simulado; entregue segue idempotente.
"""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s580-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Attempt, Base, Question, Simulado, SimuladoQuestao  # noqa: E402
from app.services import simulado as sim  # noqa: E402

AGORA = datetime(2026, 12, 29, 12, 0)
DONO = "user:580"


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    q = Question(owner_id=DONO, subject="Direito Constitucional",
                 topic="Art. 5", statement="Questao?",
                 option_a="A", option_b="B", option_c="C",
                 option_d="D", option_e="E", correct_option="A",
                 answer_verified=True)
    db.add(q)
    db.commit()
    aberta = Simulado(owner_id=DONO, status="em_andamento",
                      iniciado_em=AGORA - timedelta(hours=1),
                      prazo_em=AGORA + timedelta(hours=2),
                      duracao_segundos=10800, total_gerais=1,
                      total_especificos=0, nota_maxima=1)
    entregue = Simulado(owner_id=DONO, status="entregue",
                        iniciado_em=AGORA - timedelta(days=1),
                        prazo_em=AGORA - timedelta(days=1)
                        + timedelta(hours=3),
                        entregue_em=AGORA - timedelta(days=1, hours=-1),
                        duracao_segundos=10800, tempo_usado_segundos=3600,
                        nota=1, nota_maxima=1, acertos_gerais=1,
                        total_gerais=1, acertos_especificos=0,
                        total_especificos=0)
    db.add_all([aberta, entregue])
    db.commit()
    for s in (aberta, entregue):
        db.add(SimuladoQuestao(simulado_id=s.id, question_id=q.id,
                               ordem=1, bloco="gerais", peso=1,
                               resposta="A", acertou=True))
    db.commit()
    ids = (aberta.id, entregue.id)
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE simulados SET status = ' Em_Andamento '"
            " WHERE id = :i"), {"i": ids[0]})
        conn.execute(text(
            "UPDATE simulados SET status = ' Entregue '"
            " WHERE id = :i"), {"i": ids[1]})
    db.expire_all()
    return db, ids


def test_status_caixa_nao_some_da_prova():
    db, (aberta_id, _entregue_id) = _db()
    atual = sim.atual(db, DONO, AGORA)
    assert atual is not None and atual.id == aberta_id, atual
    detalhe = sim.detalhe(db, atual, AGORA)
    json.dumps(detalhe, allow_nan=False)
    assert detalhe["status"] == "em_andamento", detalhe
    assert detalhe["restante_segundos"] == 7200, detalhe
    assert "resultado" not in detalhe, detalhe


def test_entregue_caixa_revela_e_nao_duplica():
    db, (_aberta_id, entregue_id) = _db()
    entregue = db.get(Simulado, entregue_id)
    detalhe = sim.detalhe(db, entregue, AGORA)
    assert detalhe["status"] == "entregue", detalhe
    assert detalhe["resultado"]["nota"] == 1, detalhe
    historico = sim.historico(db, DONO)
    assert [h["id"] for h in historico] == [entregue_id], historico
    antes = db.query(Attempt).count()
    sim.entregar(db, entregue, AGORA)
    assert db.query(Attempt).count() == antes, "entrega duplicou"


if __name__ == "__main__":
    test_status_caixa_nao_some_da_prova()
    test_entregue_caixa_revela_e_nao_duplica()
    print("S-580 OK")
