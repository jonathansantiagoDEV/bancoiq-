"""P1.5 — saneamento NÃO pode apagar questão com gabarito conflitante.

Regras documentadas:
- Conflito = dois ou mais gabaritos PREENCHIDOS e diferentes no grupo de
  duplicatas. Grupo em conflito NÃO mescla e NÃO apaga: TODAS as cópias vão
  para a Curadoria (needs_review) com motivo "gabarito conflitante", histórico
  intacto em cada uma. Vale também para grupo A/A/C: as três vão, nenhuma é
  escolhida como certa pelo sistema.
- Gabarito vazio + preenchido NÃO é conflito (complementação): mescla normal
  e fica a cópia com gabarito.
- Simulação (aplicar=False) relata o conflito sem gravar nada.
- Decisão do dono: marcar a letra certa nas cópias (revalidar NÃO libera uma
  cópia sozinha enquanto o motivo de conflito existir) e rodar o saneamento
  de novo; com gabaritos iguais, mescla normal (regressão P0.4).
SQLite com PRAGMA foreign_keys=ON.
Roda: python tests/test_p15_gabarito_conflitante.py
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-p15-")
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


def _questao(db, statement, gabarito, explanation="comentário fundamentado"):
    q = Question(owner_id=OWNER, subject="Direito Constitucional",
                 topic="Teste", statement=statement,
                 option_a=OPTS["A"], option_b=OPTS["B"], option_c=OPTS["C"],
                 option_d=OPTS["D"], option_e=OPTS["E"],
                 correct_option=gabarito, explanation=explanation,
                 answer_verified=bool(gabarito))
    db.add(q)
    db.flush()
    return q


def _estado(db):
    db.expire_all()
    return {q.id: (q.correct_option, bool(q.needs_review), q.review_reasons or "")
            for q in db.query(Question).all()}


def main():
    db = SessionLocal()
    sim = Simulado(owner_id=OWNER, prazo_em=datetime.utcnow() + timedelta(hours=3))
    db.add(sim)
    db.flush()

    # Par em conflito: mesma questão, gabaritos A x C, com histórico nas duas
    qa = _questao(db, "Questão um sobre direitos fundamentais?", "A")
    qc = _questao(db, "Questão um sobre direitos fundamentais?", "C")
    db.add(Attempt(owner_id=OWNER, question_id=qa.id, selected_option="A",
                   is_correct=True, elapsed_seconds=40))
    db.add(Attempt(owner_id=OWNER, question_id=qc.id, selected_option="C",
                   is_correct=True, elapsed_seconds=50))
    db.add(RevisaoEspacada(owner_id=OWNER, question_id=qc.id, etapa=1,
                           vencimento=datetime.utcnow() + timedelta(days=3),
                           erros=1))
    db.add(SimuladoQuestao(simulado_id=sim.id, question_id=qa.id, ordem=1,
                           bloco="especificos", resposta="A", acertou=True))
    db.commit()
    ids_conflito = {qa.id, qc.id}

    # 1) Simulação relata o conflito e não grava nada
    antes = _estado(db)
    rel = saneamento.sanear(db, OWNER, aplicar=False)
    assert _estado(db) == antes, "simulação gravou alteração"
    assert rel["grupos_com_gabarito_divergente"] == 1, rel

    # 2) Aplicando: NENHUMA cópia é apagada nem mesclada; as duas na Curadoria
    rel = saneamento.sanear(db, OWNER, aplicar=True)
    estado = _estado(db)
    assert ids_conflito <= set(estado), \
        f"CONFLITO APAGOU CÓPIA: restaram {sorted(estado)}"
    for qid in ids_conflito:
        gab, review, motivos = estado[qid]
        assert review and "gabarito conflitante" in motivos, \
            f"Q{qid} fora da Curadoria ou sem motivo: {estado[qid]}"
    assert estado[qa.id][0] == "A" and estado[qc.id][0] == "C", \
        "sistema escolheu/trocou gabarito sozinho"
    assert rel["duplicadas_removidas"] == 0, rel
    assert rel.get("questoes_curadoria_conflito") == 2, \
        f"relatório não diz quantas foram para a Curadoria: {rel.get('questoes_curadoria_conflito')}"
    # histórico intacto em cada cópia
    assert db.query(Attempt).filter_by(question_id=qa.id).count() == 1
    assert db.query(Attempt).filter_by(question_id=qc.id).count() == 1
    assert db.query(RevisaoEspacada).filter_by(question_id=qc.id).count() == 1
    assert db.query(SimuladoQuestao).filter_by(question_id=qa.id).count() == 1

    # 3) Marcar gabarito numa cópia só NÃO libera ela sozinha (revalidar)
    q = db.query(Question).get(qc.id)
    q.correct_option = "A"  # dono decidiu: certa é A, nas duas
    saneamento.revalidar([q])
    assert q.needs_review and "gabarito conflitante" in (q.review_reasons or ""), \
        "revalidar liberou cópia em conflito antes do saneamento"
    db.commit()

    # 4) Com gabaritos iguais, saneamento mescla normal (regressão P0.4)
    rel = saneamento.sanear(db, OWNER, aplicar=True)
    estado = _estado(db)
    restantes = ids_conflito & set(estado)
    assert len(restantes) == 1, f"após decisão devia mesclar: {sorted(estado)}"
    fica = restantes.pop()
    assert not estado[fica][1], "cópia que ficou continua na Curadoria"
    assert db.query(Attempt).filter_by(question_id=fica).count() == 2
    assert db.query(RevisaoEspacada).filter_by(question_id=fica).count() == 1
    assert db.query(SimuladoQuestao).filter_by(question_id=fica).count() == 1

    # 5) Grupo A/A/C: as três para a Curadoria, nenhuma apagada/escolhida
    g = [_questao(db, "Questão dois sobre licitação e pregão?", gab)
         for gab in ("A", "A", "C")]
    db.commit()
    rel = saneamento.sanear(db, OWNER, aplicar=True)
    estado = _estado(db)
    assert {x.id for x in g} <= set(estado), "grupo A/A/C apagou cópia"
    for x in g:
        assert estado[x.id][1] and "gabarito conflitante" in estado[x.id][2], \
            f"Q{x.id} do grupo A/A/C fora da Curadoria: {estado[x.id]}"
    assert rel["questoes_curadoria_conflito"] == 3, rel

    # 6) Vazio + preenchido não é conflito: mescla e fica o preenchido
    vazia = _questao(db, "Questão três sobre improbidade administrativa?", None)
    cheia = _questao(db, "Questão três sobre improbidade administrativa?", "B")
    db.commit()
    rel = saneamento.sanear(db, OWNER, aplicar=True)
    estado = _estado(db)
    assert cheia.id in estado and vazia.id not in estado, \
        f"vazio+preenchido devia mesclar ficando o preenchido: {sorted(estado)}"
    assert estado[cheia.id][0] == "B" and not estado[cheia.id][1]

    print("P1.5 OK: conflito não mescla nem apaga, cópias na Curadoria com "
          "motivo, histórico intacto, simulação relata sem gravar, "
          "A/A/C todas na Curadoria, vazio+preenchido mescla")
    return 0


if __name__ == "__main__":
    sys.exit(main())
