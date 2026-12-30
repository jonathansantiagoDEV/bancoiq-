"""S-693: simulado legado com questao em Curadoria/arquivada ou
com gabarito NAO verificado (flags em texto de coluna antiga:
needs_review=" true ", arquivada="sim", answer_verified=
"false") pontuava na entrega e revelava gabarito/comentario no
detalhe entregue, embora montar ja exclua essas questoes
(S-631) e o registro de resposta as recuse/nao pontue (S-654).
Entrega so corrige o que montar aceitaria hoje: inelegivel
vira invalida (acertou None, peso fora da nota, S-263) e nao
revela gabarito; verificada " sim " segue pontuando/revelando.
Nunca inventar gabarito.
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s693-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import (Attempt, Base, Question, Simulado,  # noqa: E402
                        SimuladoQuestao)
from app.services import simulado as sim  # noqa: E402

AGORA = datetime(2026, 12, 30, 12, 0)
DONO = "user:693"


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    ids = []
    for enunciado in ("Questao verificada s693?",
                      "Questao nao verificada s693?",
                      "Questao curadoria s693?",
                      "Questao arquivada s693?"):
        q = Question(owner_id=DONO, subject="Direito Constitucional",
                     topic="Art. 5", statement=enunciado,
                     option_a="certa", option_b="B", option_c="C",
                     option_d="D", option_e="E", correct_option="A",
                     explanation="Comentario s693",
                     legal_basis="CF art. 5",
                     answer_verified=True, needs_review=False,
                     arquivada=False)
        db.add(q)
        db.commit()
        ids.append(q.id)
    s = Simulado(owner_id=DONO, status="em_andamento",
                 iniciado_em=AGORA - timedelta(minutes=10),
                 prazo_em=AGORA + timedelta(hours=2),
                 duracao_segundos=10800, total_gerais=4,
                 total_especificos=0, nota_maxima=4)
    db.add(s)
    db.commit()
    for ordem, qid in enumerate(ids, start=1):
        db.add(SimuladoQuestao(simulado_id=s.id, question_id=qid,
                               ordem=ordem, bloco="gerais", peso=1,
                               resposta="A"))
    db.commit()
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE questions SET answer_verified=' sim ',"
            " needs_review='false' WHERE id=:i"), {"i": ids[0]})
        conn.execute(text(
            "UPDATE questions SET answer_verified='false' WHERE id=:i"),
            {"i": ids[1]})
        conn.execute(text(
            "UPDATE questions SET needs_review=' true ' WHERE id=:i"),
            {"i": ids[2]})
        conn.execute(text(
            "UPDATE questions SET arquivada='sim' WHERE id=:i"),
            {"i": ids[3]})
    db.expire_all()
    return db, s.id, ids


def test_entrega_nao_pontua_nem_revela_inelegivel():
    db, sid, _ids = _db()
    s = sim.entregar(db, db.get(Simulado, sid), agora=AGORA)
    itens = (db.query(SimuladoQuestao).filter_by(simulado_id=sid)
             .order_by(SimuladoQuestao.ordem).all())
    assert [i.acertou for i in itens] == [True, None, None, None], \
        [i.acertou for i in itens]
    tentativas = db.query(Attempt).order_by(Attempt.id).all()
    assert [t.is_correct for t in tentativas] == \
        [True, None, None, None], [t.is_correct for t in tentativas]
    assert (s.nota, s.nota_maxima, s.acertos_gerais,
            s.total_gerais) == (1, 1, 1, 1), \
        (s.nota, s.nota_maxima, s.acertos_gerais, s.total_gerais)
    detalhe = sim.detalhe(db, db.get(Simulado, sid), agora=AGORA)
    questoes = detalhe["questoes"]
    assert [q["correct_option"] for q in questoes] == \
        ["A", None, None, None], questoes
    assert [q["explanation"] for q in questoes] == \
        ["Comentario s693", "", "", ""], questoes


if __name__ == "__main__":
    test_entrega_nao_pontua_nem_revela_inelegivel()
    print("S-693 OK")
