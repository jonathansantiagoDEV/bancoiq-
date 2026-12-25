"""S-245 GRAVE: apagar import nao apaga historico de outra conta.

_delete_questions (delete_import/delete_unanswered) apagava
Attempt/RevisaoEspacada/SimuladoQuestao so por question_id, sem
dono: admin apagando um arquivo da base compartilhada destruia
progresso, revisao e item de simulado entregue de qualquer conta
que usou a base (simulado ficava com nota/total gravados sem item)
e deixava card de erro/destaque orfaos.

Regra (mesmo principio do reprocessar e da LGPD): questao com
referencia de outro dono e arquivada e desvinculada do arquivo,
nunca apagada; sem referencia alheia, apaga limpando tambem o
card de erro e o destaque do dono do arquivo.
"""
import os
import sys
import tempfile
import uuid
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s245-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"

from app import main as main_mod  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.models import (Attempt, BancoUsuario, DestaqueTexto,  # noqa: E402
                        ItemRevisao, Question, RevisaoEspacada, Simulado,
                        SimuladoQuestao, SourceFile, User)

OPTS = {"A": "alfa", "B": "beta", "C": "gama", "D": "delta", "E": "epsilon"}


def _questao(db, arq, owner, statement, gabarito="A"):
    q = Question(owner_id=owner, source_file_id=arq.id,
                 subject="Direito Constitucional", topic="Teste",
                 statement=statement, option_a=OPTS["A"], option_b=OPTS["B"],
                 option_c=OPTS["C"], option_d=OPTS["D"], option_e=OPTS["E"],
                 correct_option=gabarito, explanation="porque sim",
                 answer_verified=bool(gabarito), needs_review=False,
                 review_reasons="")
    db.add(q)
    db.flush()
    return q


def _historico_alheio(db, q, dono="user:2"):
    """Progresso da conta comum sobre a questao (da base)."""
    db.add(Attempt(owner_id=dono, question_id=q.id, selected_option="B",
                   is_correct=False, elapsed_seconds=30))
    db.add(RevisaoEspacada(owner_id=dono, question_id=q.id, etapa=0,
                           vencimento=datetime.utcnow() + timedelta(days=1),
                           erros=1))
    sim = Simulado(owner_id=dono, status="entregue",
                   prazo_em=datetime.utcnow(), nota=0, nota_maxima=2,
                   total_especificos=1, acertos_especificos=0)
    db.add(sim)
    db.flush()
    db.add(SimuladoQuestao(simulado_id=sim.id, question_id=q.id, ordem=1,
                           bloco="especificos", peso=2, resposta="B",
                           acertou=False))
    db.add(ItemRevisao(owner_id=dono, tipo="erro", ref=str(q.id),
                       titulo=q.statement[:400],
                       vencimento=datetime.utcnow() + timedelta(days=1)))
    db.add(DestaqueTexto(owner_id=dono, client_id=f"d-{q.id}",
                         scope=f"q:{q.id}:enunciado", texto="trecho"))
    db.flush()
    return sim.id


def test_apagar_import_da_base_preserva_historico_alheio():
    db = SessionLocal()
    sufixo = uuid.uuid4().hex[:8]
    try:
        for uid, email in ((1, "admin@exemplo.com"), (2, "comum@exemplo.com")):
            if db.get(User, uid) is None:
                db.add(User(id=uid, email=email, password_hash="x"))
            linha = db.get(BancoUsuario, f"user:{uid}")
            if linha is None:
                db.add(BancoUsuario(owner_id=f"user:{uid}", base_ativada=True))
            else:
                linha.base_ativada = True
        db.flush()
        arq_base = SourceFile(owner_id="local-dev", original_name="base.pdf",
                              stored_path=f"{_tmp}/base.pdf",
                              mime_type="application/pdf", sha256="a" * 64,
                              extracted_text="texto")
        db.add(arq_base)
        db.flush()
        usada = _questao(db, arq_base, "local-dev",
                         f"Questao da base usada pela comum {sufixo}?")
        sem_uso = _questao(db, arq_base, "local-dev",
                           f"Questao da base sem uso {sufixo}?")
        sem_gab_usada = _questao(db, arq_base, "local-dev",
                                 f"Sem gabarito usada {sufixo}?", None)
        sim_id = _historico_alheio(db, usada)
        _historico_alheio(db, sem_gab_usada)
        # card/destaque do dono do arquivo na questao sem uso alheio:
        # apagar nao pode deixar orfao
        db.add(ItemRevisao(owner_id="local-dev", tipo="erro",
                           ref=str(sem_uso.id), titulo="x",
                           vencimento=datetime.utcnow()))
        db.add(DestaqueTexto(owner_id="local-dev",
                             client_id=f"d-{sem_uso.id}",
                             scope=f"q:{sem_uso.id}:enunciado", texto="t"))
        db.commit()
        ids = (usada.id, sem_uso.id, sem_gab_usada.id, arq_base.id)

        # apagar sem-gabarito: a usada pela comum nao some nem perde
        # o historico dela
        main_mod.delete_unanswered(ids[3], None, aluno="user:1", db=db)
        db.expire_all()
        q = db.get(Question, ids[2])
        assert q is not None and q.arquivada and q.source_file_id is None, \
            (q, q.arquivada if q else None, q.source_file_id if q else None)
        assert db.query(Attempt).filter_by(
            owner_id="user:2", question_id=ids[2]).count() == 1

        # apagar o arquivo inteiro da base
        main_mod.delete_import(ids[3], None, aluno="user:1", db=db)
        db.expire_all()
        # usada: arquivada e desvinculada, historico da comum intacto
        q = db.get(Question, ids[0])
        assert q is not None and q.arquivada and q.source_file_id is None, \
            (q, q.arquivada if q else None, q.source_file_id if q else None)
        assert db.query(Attempt).filter_by(
            owner_id="user:2", question_id=ids[0]).count() == 1
        assert db.query(RevisaoEspacada).filter_by(
            owner_id="user:2", question_id=ids[0]).count() == 1
        assert db.query(SimuladoQuestao).filter_by(
            simulado_id=sim_id, question_id=ids[0]).count() == 1
        assert db.query(ItemRevisao).filter_by(
            owner_id="user:2", tipo="erro", ref=str(ids[0])).count() == 1
        assert db.query(DestaqueTexto).filter_by(
            owner_id="user:2", scope=f"q:{ids[0]}:enunciado").count() == 1
        # sem uso alheio: apagada de verdade, sem orfao do dono
        assert db.get(Question, ids[1]) is None
        assert db.query(ItemRevisao).filter_by(
            owner_id="local-dev", tipo="erro", ref=str(ids[1])).count() == 0
        assert db.query(DestaqueTexto).filter_by(
            owner_id="local-dev", scope=f"q:{ids[1]}:enunciado").count() == 0
        # arquivo saiu
        assert db.get(SourceFile, ids[3]) is None
    finally:
        db.close()


if __name__ == "__main__":
    test_apagar_import_da_base_preserva_historico_alheio()
    print("PASS s245")
