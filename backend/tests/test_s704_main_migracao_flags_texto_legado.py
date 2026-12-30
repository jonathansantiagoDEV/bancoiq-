"""S-704: flags legadas em texto na migracao de historico
(main._migrar_historico_questao, reprocessar/duplicada):
concluida/concluido="false"/"0" liam True no ORM e a revisao/
card mesclado nascia concluido (some da fila) mesmo com um lado
aberto; marcada_revisar="false"/"nao" virava marcada e
acertou="false" copiado cru virava acerto no simulado.

Leitura pelo CAST p/ texto (padrao S-678): so afirmativo
explicito conclui/marca; acertou negativo explicito vale False,
sem inventar acerto."""
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s704-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import main as main_mod  # noqa: E402
from app.models import (Base, ItemRevisao, Question, RevisaoEspacada,  # noqa: E402
                        Simulado, SimuladoQuestao)

AGORA = datetime(2026, 12, 30, 12, 0)
DONO = "user:704"


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    ids = []
    for enunciado in ("Questao origem s704?", "Questao destino s704?"):
        q = Question(owner_id=DONO, subject="Direito Constitucional",
                     topic="Art. 5", statement=enunciado,
                     option_a="A", option_b="B", option_c="C",
                     option_d="D", option_e="E", correct_option="A",
                     answer_verified=True, needs_review=False,
                     arquivada=False)
        db.add(q)
        db.commit()
        ids.append(q.id)
    origem, destino = ids
    # revisao: destino concluida de verdade, origem aberta em texto
    db.add(RevisaoEspacada(owner_id=DONO, question_id=origem, etapa=1,
                           vencimento=AGORA + timedelta(days=1),
                           concluida=False))
    db.add(RevisaoEspacada(owner_id=DONO, question_id=destino, etapa=1,
                           vencimento=AGORA + timedelta(days=1),
                           concluida=True))
    # card de erro: destino concluido em texto afirmativo, origem "0"
    db.add(ItemRevisao(owner_id=DONO, tipo="erro", ref=str(origem),
                       etapa=1, vencimento=AGORA + timedelta(days=1),
                       concluido=False))
    db.add(ItemRevisao(owner_id=DONO, tipo="erro", ref=str(destino),
                       etapa=1, vencimento=AGORA + timedelta(days=1),
                       concluido=True))
    sim = Simulado(owner_id=DONO, prazo_em=AGORA + timedelta(hours=3))
    db.add(sim)
    db.commit()
    db.add(SimuladoQuestao(simulado_id=sim.id, question_id=origem,
                           ordem=1, bloco="especificos", resposta="B",
                           marcada_revisar=False, acertou=False))
    db.add(SimuladoQuestao(simulado_id=sim.id, question_id=destino,
                           ordem=2, bloco="especificos", resposta=None,
                           marcada_revisar=False, acertou=None))
    db.commit()
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE revisao_espacada SET concluida='false'"
            " WHERE question_id=:i"), {"i": origem})
        conn.execute(text(
            "UPDATE itens_revisao SET concluido='0' WHERE ref=:r"),
            {"r": str(origem)})
        conn.execute(text(
            "UPDATE itens_revisao SET concluido=' sim ' WHERE ref=:r"),
            {"r": str(destino)})
        conn.execute(text(
            "UPDATE simulado_questoes SET marcada_revisar='nao',"
            " acertou='false' WHERE question_id=:i"), {"i": origem})
        conn.execute(text(
            "UPDATE simulado_questoes SET marcada_revisar='false'"
            " WHERE question_id=:i"), {"i": destino})
    db.expire_all()
    return db, origem, destino


def test_migracao_nao_conclui_nem_marca_por_texto_negativo():
    db, origem, destino = _db()
    main_mod._migrar_historico_questao(db, origem, destino)
    db.commit()
    db.expire_all()
    rev = db.query(RevisaoEspacada).filter_by(
        owner_id=DONO, question_id=destino).one()
    assert rev.concluida is False, rev.concluida
    item = db.query(ItemRevisao).filter_by(
        owner_id=DONO, tipo="erro", ref=str(destino)).one()
    assert item.concluido is False, item.concluido
    sq = db.query(SimuladoQuestao).filter_by(question_id=destino).one()
    assert sq.resposta == "B", sq.resposta
    assert sq.acertou is False, sq.acertou
    assert sq.marcada_revisar is False, sq.marcada_revisar


if __name__ == "__main__":
    test_migracao_nao_conclui_nem_marca_por_texto_negativo()
    print("S-704 OK")
