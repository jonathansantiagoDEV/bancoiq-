"""S-668: arquivada legada em texto nos caminhos de importacao
do main: 'true' nao casava o isnot(True) e (1) apagar
sem-gabarito do arquivo APAGAVA questao arquivada (historico
preservado virava exclusao) e contava arquivada como restante;
(2) no reprocesso, _migrar_historico_questao lia
concluida/concluido='false' como True no bool() do ORM e a
revisao/card que ainda estava ativo ficava concluido ao fundir
com a copia concluida (marcada_revisar='false' idem marcava).
S-641..S-644 sanearam lista/stats/imports-contagens; apagar
sem-gabarito e a fusao de historico ficaram.

So afirmativa explicita (true/1/sim pelo CAST) e arquivada/
concluida/marcada; negativa em texto segue ativa, sem apagar.
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s668-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import main  # noqa: E402
from app.models import (Base, ItemRevisao, Question,  # noqa: E402
                        RevisaoEspacada, Simulado, SimuladoQuestao,
                        SourceFile)

DONO = "user:668"
AGORA = datetime(2026, 12, 30, 12, 0)


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    return db, engine


def _questao(db, enunciado, gabarito, arquivo_id=None):
    q = Question(owner_id=DONO, source_file_id=arquivo_id,
                 subject="Direito Constitucional", topic="Art. 5",
                 statement=enunciado, option_a="A", option_b="B",
                 option_c="C", option_d="D", option_e="E",
                 correct_option=gabarito, answer_verified=True,
                 needs_review=False, arquivada=False)
    db.add(q)
    db.flush()
    return q.id


def test_apagar_sem_gabarito_preserva_arquivada_texto():
    db, engine = _db()
    arq = SourceFile(owner_id=DONO, original_name="prova.txt",
                     stored_path="x", mime_type="text/plain",
                     sha256="s668")
    db.add(arq)
    db.flush()
    arquivada = _questao(db, "Arquivada sem gabarito?", None, arq.id)
    sem_gabarito = _questao(db, "Boa sem gabarito?", None, arq.id)
    com_gabarito = _questao(db, "Boa com gabarito?", "A", arq.id)
    db.commit()
    with engine.begin() as conn:
        conn.execute(text("UPDATE questions SET arquivada='true'"
                          " WHERE id=:i"), {"i": arquivada})
        conn.execute(text("UPDATE questions SET arquivada='false'"
                          " WHERE id IN (:a,:b)"),
                     {"a": sem_gabarito, "b": com_gabarito})
    db.expire_all()
    out = main.delete_unanswered(arq.id, None, aluno=DONO, db=db)
    assert out["deleted_questions"] == 1, out
    restantes = {q.id for q in db.query(Question).all()}
    assert restantes == {arquivada, com_gabarito}, restantes
    assert "1 continuam" in out["message"], out


def test_migrar_historico_concluida_texto_nao_conclui():
    db, engine = _db()
    origem = _questao(db, "Origem?", "A")
    destino = _questao(db, "Destino?", "A")
    sim = Simulado(owner_id=DONO, status="em_andamento",
                   iniciado_em=AGORA,
                   prazo_em=AGORA + timedelta(hours=3))
    db.add(sim)
    db.flush()
    for qid, concluida, marcada in ((origem, False, False),
                                    (destino, True, True)):
        db.add(RevisaoEspacada(owner_id=DONO, question_id=qid, etapa=1,
                               vencimento=AGORA, concluida=concluida,
                               criado_em=AGORA, atualizado_em=AGORA))
        db.add(ItemRevisao(owner_id=DONO, tipo="erro", ref=str(qid),
                           titulo="t", disciplina="D", topico="T",
                           etapa=1, vencimento=AGORA,
                           concluido=concluida, criado_em=AGORA,
                           atualizado_em=AGORA))
        db.add(SimuladoQuestao(simulado_id=sim.id, question_id=qid,
                               ordem=1 if qid == origem else 2, bloco="gerais",
                               resposta="A", acertou=True,
                               marcada_revisar=marcada))
    db.commit()
    with engine.begin() as conn:
        # origem ativa gravada em texto; destino concluida de verdade
        conn.execute(text("UPDATE revisao_espacada SET"
                          " concluida='false' WHERE question_id=:i"),
                     {"i": origem})
        conn.execute(text("UPDATE itens_revisao SET concluido='false'"
                          " WHERE ref=:r"), {"r": str(origem)})
        conn.execute(text("UPDATE simulado_questoes SET"
                          " marcada_revisar='false'"
                          " WHERE question_id=:i"), {"i": origem})
        conn.execute(text("UPDATE simulado_questoes SET"
                          " marcada_revisar='false'"
                          " WHERE question_id=:i"), {"i": destino})
    db.expire_all()
    main._migrar_historico_questao(db, origem, destino)
    db.commit()
    db.expire_all()
    rev = db.query(RevisaoEspacada).filter_by(
        owner_id=DONO, question_id=destino).one()
    assert rev.concluida is False, rev.concluida
    item = db.query(ItemRevisao).filter_by(
        owner_id=DONO, tipo="erro", ref=str(destino)).one()
    assert item.concluido is False, item.concluido
    sq = db.query(SimuladoQuestao).filter_by(
        simulado_id=sim.id, question_id=destino).one()
    assert sq.marcada_revisar is False, sq.marcada_revisar


if __name__ == "__main__":
    test_apagar_sem_gabarito_preserva_arquivada_texto()
    test_migrar_historico_concluida_texto_nao_conclui()
    print("S-668 OK")
