"""S-692: flags legadas em texto no agregado de topicos
(cockpit._dados_topicos, base de Hoje/Disciplinas/busca):
needs_review="true" contava questao em Curadoria no topico;
is_correct=" sim " nao casava o is_(True) e o acerto virava
erro (erros = total - acertos) e is_correct lixo entrava no
total; concluida="false" lia True no ORM e revisao ativa
vencida contava concluida. S-604/S-641/S-595 sanearam stats/
lista/fila; o agregado ficou.

Leitura pelo CAST p/ texto: so afirmativo/negativo explicito
pontua/conclui; lixo fora, sem apagar linha.
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s692-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Attempt, Base, Question, RevisaoEspacada  # noqa: E402
from app.services import cockpit  # noqa: E402

AGORA = datetime(2026, 12, 30, 12, 0)
DONO = "user:692"


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    ids = []
    for enunciado in ("Questao boa topico s692?",
                      "Questao curadoria topico s692?"):
        q = Question(owner_id=DONO, subject="Direito Constitucional",
                     topic="Art. 5", statement=enunciado,
                     option_a="A", option_b="B", option_c="C",
                     option_d="D", option_e="E", correct_option="A",
                     answer_verified=True, needs_review=False,
                     arquivada=False)
        db.add(q)
        db.commit()
        ids.append(q.id)
    tentativas = []
    for _ in range(3):
        a = Attempt(owner_id=DONO, question_id=ids[0],
                    selected_option="A", is_correct=True,
                    created_at=AGORA - timedelta(days=1))
        db.add(a)
        db.commit()
        tentativas.append(a.id)
    db.add(RevisaoEspacada(owner_id=DONO, question_id=ids[0], etapa=0,
                           vencimento=AGORA - timedelta(days=1),
                           concluida=False))
    db.commit()
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE questions SET needs_review=' true ' WHERE id=:i"),
            {"i": ids[1]})
        for aid, valor in zip(tentativas, (" sim ", "false", "lixo")):
            conn.execute(text(
                "UPDATE attempts SET is_correct=:v WHERE id=:i"),
                {"v": valor, "i": aid})
        conn.execute(text(
            "UPDATE revisao_espacada SET concluida='false'"
            " WHERE question_id=:i"), {"i": ids[0]})
    db.expire_all()
    return db, ids


def test_topico_sem_curadoria_e_sem_acerto_inventado():
    db, ids = _db()
    topicos = cockpit._dados_topicos(db, DONO, AGORA)
    assert len(topicos) == 1, topicos
    t = next(iter(topicos.values()))
    assert t["questoes"] == 1 and t["question_ids"] == [ids[0]], t
    assert (t["tentativas"], t["acertos"], t["erros"]) == (2, 1, 1), t
    assert (t["revisao_ativas"], t["revisao_vencidas"],
            t["revisao_concluidas"]) == (1, 1, 0), t


if __name__ == "__main__":
    test_topico_sem_curadoria_e_sem_acerto_inventado()
    print("S-692 OK")
