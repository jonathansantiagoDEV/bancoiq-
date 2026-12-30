"""S-631: needs_review/arquivada legados em texto ("true" de
coluna antiga sem tipo forte) nao casavam o isnot(True) do SQL
('true' IS NOT 1 e verdade no SQLite): questao em curadoria/
arquivada entrava na fila de revisao e era montada no simulado
(gabarito nao conferido valendo na prova), e answer_verified=
'true' nao casava o is_(True) do montar (verificada sumia).
S-595/S-604/S-617 leram is_correct/concluida/acertou pelo CAST
p/ texto — as flags da questao na fila/montar ficaram.

Flag afirmativa explicita (true/1/sim pelo CAST) exclui da
fila/estatistica/montar; negativa/NULL/lixo segue como hoje
(isnot True), sem apagar questao nem inventar verificacao.
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s631-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import (Attempt, Base, Question,  # noqa: E402
                        RevisaoEspacada)
from app.services import revisao as rev  # noqa: E402
from app.services import simulado as sim  # noqa: E402

AGORA = datetime(2026, 12, 30, 12, 0)
DONO = "user:631"


def _questao(db, enunciado, **kw):
    base = dict(owner_id=DONO, subject="Direito Constitucional",
                topic="Art. 5", statement=enunciado, option_a="A",
                option_b="B", option_c="C", option_d="D", option_e="E",
                correct_option="A", answer_verified=True,
                needs_review=False, arquivada=False)
    base.update(kw)
    q = Question(**base)
    db.add(q)
    db.flush()
    return q


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    curadoria = _questao(db, "Em curadoria?")
    arquivada = _questao(db, "Arquivada?")
    boa = _questao(db, "Boa?")
    for q in (curadoria, arquivada, boa):
        db.add(RevisaoEspacada(owner_id=DONO, question_id=q.id, etapa=0,
                               vencimento=AGORA - timedelta(days=1),
                               concluida=False))
        db.add(Attempt(owner_id=DONO, question_id=q.id, is_correct=False,
                       selected_option="B", created_at=AGORA))
    db.commit()
    ids = (curadoria.id, arquivada.id, boa.id)
    with engine.begin() as conn:
        conn.execute(text("UPDATE questions SET needs_review='true'"
                          " WHERE id=:i"), {"i": ids[0]})
        conn.execute(text("UPDATE questions SET arquivada='true'"
                          " WHERE id=:i"), {"i": ids[1]})
        conn.execute(text("UPDATE questions SET needs_review='false',"
                          " arquivada='false', answer_verified='true'"
                          " WHERE id=:i"), {"i": ids[2]})
    db.expire_all()
    return db, ids


def test_fila_e_estatistica_fora_curadoria_texto():
    db, (curadoria_id, arquivada_id, boa_id) = _db()
    fila = rev.fila(db, DONO, AGORA)
    assert [q["id"] for q in fila["questoes"]] == [boa_id], fila
    assert fila["total_fila"] == 1, fila
    stats = rev.estatisticas_assuntos(db, DONO)
    assert stats["attempts"] == 1, stats


def test_simulado_montar_fora_curadoria_texto():
    db, (curadoria_id, arquivada_id, boa_id) = _db()
    escolhidas, composicao = sim.montar(db, DONO, DONO)
    assert [q.id for q, _bloco in escolhidas] == [boa_id], escolhidas
    assert composicao["total"] == 1, composicao


if __name__ == "__main__":
    test_fila_e_estatistica_fora_curadoria_texto()
    test_simulado_montar_fora_curadoria_texto()
    print("S-631 OK")
