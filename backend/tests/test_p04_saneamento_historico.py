"""P0.4 — saneamento não pode dar IntegrityError nem perder histórico.

Duplicata que será removida com attempt + revisão espaçada + simulado:
sanear deve transferir tudo para a cópia que fica. Colisão de unique
(revisão owner+questão, simulado+questão) usa a regra do P0.3: revisão
mantém a etapa maior somando erros, concluída só se as duas; simulado não
duplica e preserva a resposta já dada. Simulação (aplicar=False) não pode
quebrar nem gravar nada. Arquivada continua ignorada (P0.3).
Próximo passo natural (P1.5, NÃO coberto aqui): duplicatas com gabarito
conflitante não devem mesclar.
SQLite com PRAGMA foreign_keys=ON (sem isso o bug não aparece).
Roda: python tests/test_p04_saneamento_historico.py
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-p04-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"

from sqlalchemy import event  # noqa: E402

from app.database import SessionLocal, engine  # noqa: E402


@event.listens_for(engine, "connect")
def _fk_on(dbapi_conn, _rec):
    dbapi_conn.execute("PRAGMA foreign_keys=ON")


from app import main as _main  # noqa: E402,F401  (boot cria as tabelas)
from app.models import (Attempt, Question, RevisaoEspacada, Simulado,  # noqa: E402
                        SimuladoQuestao)
from app.services import saneamento  # noqa: E402

OWNER = "user:1"
OPTS = {"A": "alfa", "B": "beta", "C": "gama", "D": "delta", "E": "epsilon"}


def _questao(db, statement, explanation, arquivada=False):
    q = Question(owner_id=OWNER, subject="Direito Constitucional",
                 topic="Teste", statement=statement,
                 option_a=OPTS["A"], option_b=OPTS["B"], option_c=OPTS["C"],
                 option_d=OPTS["D"], option_e=OPTS["E"], correct_option="A",
                 explanation=explanation, answer_verified=True,
                 arquivada=arquivada)
    db.add(q)
    db.flush()
    return q


def _contagens(db):
    db.expire_all()
    return {m.__tablename__: db.query(m).count()
            for m in (Question, Attempt, RevisaoEspacada, SimuladoQuestao)}


def main():
    db = SessionLocal()
    sim = Simulado(owner_id=OWNER, prazo_em=datetime.utcnow() + timedelta(hours=3))
    db.add(sim)
    db.flush()

    # Par 1: cópia que fica (comentário completo) x duplicata com histórico
    fica = _questao(db, "Questão um sobre direitos fundamentais?",
                    "comentário completo e fundamentado da cópia boa")
    sai = _questao(db, "Questão um sobre direitos fundamentais?", "curto")
    att = Attempt(owner_id=OWNER, question_id=sai.id, selected_option="B",
                  is_correct=False, elapsed_seconds=60)
    rev = RevisaoEspacada(owner_id=OWNER, question_id=sai.id, etapa=1,
                          vencimento=datetime.utcnow() + timedelta(days=3),
                          erros=2)
    sq = SimuladoQuestao(simulado_id=sim.id, question_id=sai.id, ordem=1,
                         bloco="especificos", resposta="B", acertou=False)
    # Arquivada idêntica à que fica: saneamento ignora (P0.3), histórico intacto
    arq = _questao(db, "Questão um sobre direitos fundamentais?",
                   "arquivada com histórico", arquivada=True)
    rev_arq = RevisaoEspacada(owner_id="user:2", question_id=arq.id, etapa=0,
                              vencimento=datetime.utcnow() + timedelta(days=1),
                              erros=1)
    db.add_all([att, rev, sq, rev_arq])
    db.commit()
    ids = {"fica": fica.id, "sai": sai.id, "arq": arq.id, "att": att.id,
           "rev": rev.id, "sq": sq.id, "rev_arq": rev_arq.id, "sim": sim.id}

    # Simulação: não pode quebrar nem gravar nada
    antes = _contagens(db)
    try:
        rel = saneamento.sanear(db, OWNER, aplicar=False)
    except Exception as e:  # noqa: BLE001
        raise AssertionError(f"SIMULAÇÃO QUEBROU: {type(e).__name__}: {e}")
    assert rel["duplicadas_removidas"] == 1, rel
    assert _contagens(db) == antes, (_contagens(db), antes)
    assert db.query(Question).filter_by(id=ids["sai"]).first() is not None

    # Aplicando: histórico inteiro passa para a cópia que fica
    try:
        rel = saneamento.sanear(db, OWNER, aplicar=True)
    except Exception as e:  # noqa: BLE001
        raise AssertionError(f"SANEAR QUEBROU: {type(e).__name__}: {e}")
    db.expire_all()
    assert db.query(Question).filter_by(id=ids["sai"]).first() is None
    assert db.query(Attempt).filter_by(id=ids["att"]).one().question_id == ids["fica"]
    r = db.query(RevisaoEspacada).filter_by(id=ids["rev"]).one()
    assert (r.question_id, r.etapa, r.erros) == (ids["fica"], 1, 2), r
    s = db.query(SimuladoQuestao).filter_by(id=ids["sq"]).one()
    assert (s.question_id, s.resposta) == (ids["fica"], "B"), s
    # arquivada intocada
    assert db.query(Question).filter_by(id=ids["arq"]).one().arquivada
    assert db.query(RevisaoEspacada).filter_by(id=ids["rev_arq"]).one().question_id == ids["arq"]

    # Par 2: colisão de unique — as duas cópias têm revisão e estão no simulado
    fica2 = _questao(db, "Questão dois sobre controle de constitucionalidade?",
                     "comentário completo e fundamentado da cópia boa")
    sai2 = _questao(db, "Questão dois sobre controle de constitucionalidade?",
                    "curto")
    venc_fica = datetime.utcnow() + timedelta(days=7)
    rev_fica = RevisaoEspacada(owner_id=OWNER, question_id=fica2.id, etapa=2,
                               vencimento=venc_fica, erros=1, acertos_seguidos=2,
                               concluida=True)
    rev_sai = RevisaoEspacada(owner_id=OWNER, question_id=sai2.id, etapa=0,
                              vencimento=datetime.utcnow() + timedelta(days=1),
                              erros=3, concluida=False)
    sq_fica = SimuladoQuestao(simulado_id=ids["sim"], question_id=fica2.id,
                              ordem=2, bloco="especificos")
    sq_sai = SimuladoQuestao(simulado_id=ids["sim"], question_id=sai2.id,
                             ordem=3, bloco="especificos", resposta="A",
                             acertou=True, marcada_revisar=True)
    db.add_all([rev_fica, rev_sai, sq_fica, sq_sai])
    db.commit()
    ids2 = {"fica": fica2.id, "sai": sai2.id, "rev_fica": rev_fica.id,
            "sq_fica": sq_fica.id}

    saneamento.sanear(db, OWNER, aplicar=True)
    db.expire_all()
    assert db.query(Question).filter_by(id=ids2["sai"]).first() is None
    revs = db.query(RevisaoEspacada).filter_by(owner_id=OWNER,
                                               question_id=ids2["fica"]).all()
    assert len(revs) == 1, revs
    r = revs[0]
    # etapa maior vence, erros somam, concluída só se as duas
    assert (r.etapa, r.erros, r.concluida) == (2, 4, False), r
    sqs = db.query(SimuladoQuestao).filter_by(simulado_id=ids["sim"],
                                              question_id=ids2["fica"]).all()
    assert len(sqs) == 1, sqs
    # não duplica e preserva a resposta já dada (estava na cópia removida)
    assert (sqs[0].resposta, sqs[0].acertou, sqs[0].marcada_revisar) == ("A", True, True), sqs[0]

    print("P0.4 OK: saneamento transfere revisão/simulado/attempt, colisão de "
          "unique resolvida, simulação não quebra nem grava, arquivada ignorada")


if __name__ == "__main__":
    main()
