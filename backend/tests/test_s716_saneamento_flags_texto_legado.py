"""S-716: flags legadas em texto no saneamento: arquivada=
"true" nao casava o isnot(True) cru de sanear e a arquivada
entrava no saneamento, podendo ser APAGADA como duplicata
(arquivada e historico preservado, P0.3); needs_review=
"false" lia True no ORM e a boa contava como bloqueada no
antes_ativas. Na fusao de duplicata, concluida/concluido/
marcada_revisar="false" tambem liam True no bool() cru:
revisao/card nao concluidos saiam concluidos (somem da fila)
e item nao marcado saia marcado. S-535 saneou etapa/erros e
nao-texto — as flags ficaram.

Leitura pelo CAST p/ texto (padrao S-641/S-678): so
afirmativo explicito arquiva/conclui/marca; negativa nao.
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s716-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import (Base, ItemRevisao, Question,  # noqa: E402
                        RevisaoEspacada, Simulado, SimuladoQuestao)
from app.services import saneamento  # noqa: E402

AGORA = datetime(2026, 12, 30, 12, 0)
DONO = "user:716"
ENUNCIADO = "Questao duplicada s716 sobre direitos fundamentais?"


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    return db, engine


def _questao(db, enunciado=ENUNCIADO):
    q = Question(owner_id=DONO, subject="Direito Constitucional",
                 topic="Art. 5", statement=enunciado,
                 option_a="certa", option_b="B", option_c="C",
                 option_d="D", option_e="E", correct_option="A",
                 explanation="Comentario s716 completo.",
                 answer_verified=True, needs_review=False,
                 arquivada=False)
    db.add(q)
    db.commit()
    return q.id


def test_sanear_nao_toca_arquivada_texto():
    db, engine = _db()
    boa = _questao(db)
    duplicata = _questao(db)
    arquivada = _questao(db)
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE questions SET needs_review='false' WHERE id=:i"),
            {"i": boa})
        conn.execute(text(
            "UPDATE questions SET arquivada='true' WHERE id=:i"),
            {"i": arquivada})
    db.expire_all()
    r = saneamento.sanear(db, DONO, aplicar=True)
    assert r["antes_total"] == 2, r
    assert r["antes_ativas"] == 2, r
    assert r["duplicadas_removidas"] == 1, r
    restantes = {q.id for q in db.query(Question).all()}
    assert arquivada in restantes, restantes
    assert len(restantes & {boa, duplicata}) == 1, restantes


def test_transferir_historico_flags_false_texto():
    db, engine = _db()
    sai = _questao(db, "Copia que sai s716?")
    fica = _questao(db, "Copia que fica s716?")
    venc = AGORA + timedelta(days=7)
    db.add_all([
        RevisaoEspacada(owner_id=DONO, question_id=sai, etapa=1,
                        vencimento=venc, concluida=False),
        RevisaoEspacada(owner_id=DONO, question_id=fica, etapa=1,
                        vencimento=venc, concluida=True),
        ItemRevisao(owner_id=DONO, tipo="erro", ref=str(sai),
                    vencimento=venc, concluido=False),
        ItemRevisao(owner_id=DONO, tipo="erro", ref=str(fica),
                    vencimento=venc, concluido=True),
    ])
    s = Simulado(owner_id=DONO, status="em_andamento",
                 prazo_em=AGORA + timedelta(hours=2))
    db.add(s)
    db.flush()
    db.add_all([
        SimuladoQuestao(simulado_id=s.id, question_id=sai, ordem=1,
                        bloco="gerais", marcada_revisar=False),
        SimuladoQuestao(simulado_id=s.id, question_id=fica, ordem=2,
                        bloco="gerais", marcada_revisar=False),
    ])
    db.commit()
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE revisao_espacada SET concluida='false'"
            " WHERE question_id=:i"), {"i": sai})
        conn.execute(text(
            "UPDATE itens_revisao SET concluido='false'"
            " WHERE ref=:r"), {"r": str(sai)})
        conn.execute(text(
            "UPDATE simulado_questoes SET marcada_revisar='false'"
            " WHERE question_id=:i"), {"i": sai})
    db.expire_all()
    saneamento.transferir_historico(db, [sai], fica)
    db.commit()
    db.expire_all()
    rev = db.query(RevisaoEspacada).filter_by(question_id=fica).one()
    assert rev.concluida is False, rev.concluida
    item = db.query(ItemRevisao).filter_by(ref=str(fica)).one()
    assert item.concluido is False, item.concluido
    sq = db.query(SimuladoQuestao).filter_by(question_id=fica).one()
    assert sq.marcada_revisar is False, sq.marcada_revisar


if __name__ == "__main__":
    test_sanear_nao_toca_arquivada_texto()
    test_transferir_historico_flags_false_texto()
    print("S-716 OK")
