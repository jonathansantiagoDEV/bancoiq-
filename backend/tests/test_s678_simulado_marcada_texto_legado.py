"""S-678: marcada_revisar legada em texto no BANCO ("false" de
coluna antiga) lia True no ORM (bool("false")): o helper
_marcada_legado do S-569 so via o True ja convertido, entao
detalhe/resumo contavam marcada que nao existe e o
responder_simulado (bool cru) devolvia marcada ao salvar so a
resposta. S-617 saneou acertou pelo CAST; a marcada ficou.

Leitura pelo CAST p/ texto (padrao S-617): so afirmativo
explicito marca; "false"/lixo/NULL nao marca, sem apagar item.
"""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s677-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import main  # noqa: E402
from app.models import Base, Question, Simulado, SimuladoQuestao  # noqa: E402
from app.schemas import SimuladoRespostaIn  # noqa: E402
from app.services import simulado as sim  # noqa: E402

DONO = "user:677"


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    qids = []
    for enunciado in ("Questao nao marcada?", "Questao marcada?"):
        q = Question(owner_id=DONO, subject="Direito Constitucional",
                     topic="Art. 5", statement=enunciado,
                     option_a="A", option_b="B", option_c="C",
                     option_d="D", option_e="E", correct_option="A",
                     answer_verified=True)
        db.add(q)
        db.commit()
        qids.append(q.id)
    agora = datetime.utcnow()
    s = Simulado(owner_id=DONO, status="em_andamento",
                 iniciado_em=agora - timedelta(minutes=10),
                 prazo_em=agora + timedelta(hours=2),
                 duracao_segundos=10800, total_gerais=1,
                 total_especificos=1, nota_maxima=3)
    db.add(s)
    db.commit()
    db.add(SimuladoQuestao(simulado_id=s.id, question_id=qids[0], ordem=1,
                           bloco="gerais", peso=1, marcada_revisar=False))
    db.add(SimuladoQuestao(simulado_id=s.id, question_id=qids[1], ordem=2,
                           bloco="especificos", peso=2, marcada_revisar=True))
    db.commit()
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE simulado_questoes SET marcada_revisar='false'"
            " WHERE simulado_id=:s AND question_id=:q"),
            {"s": s.id, "q": qids[0]})
        conn.execute(text(
            "UPDATE simulado_questoes SET marcada_revisar=' sim '"
            " WHERE simulado_id=:s AND question_id=:q"),
            {"s": s.id, "q": qids[1]})
    db.expire_all()
    return db, s.id, qids


def test_detalhe_e_resumo_marcada_false_texto_nao_marca():
    db, sid, qids = _db()
    detalhe = sim.detalhe(db, db.get(Simulado, sid))
    json.dumps(detalhe, allow_nan=False)
    por_id = {q["id"]: q for q in detalhe["questoes"]}
    assert por_id[qids[0]]["marcada_revisar"] is False, detalhe
    assert por_id[qids[1]]["marcada_revisar"] is True, detalhe
    assert detalhe["marcadas_revisar"] == 1, detalhe


def test_responder_so_resposta_nao_inventa_marcada():
    db, sid, qids = _db()
    out = main.responder_simulado(
        sid, 1, SimuladoRespostaIn(resposta="B"),
        request=None, aluno=DONO, db=db)
    assert out["resposta"] == "B", out
    assert out["marcada_revisar"] is False, out
    out2 = main.responder_simulado(
        sid, 2, SimuladoRespostaIn(resposta="A"),
        request=None, aluno=DONO, db=db)
    assert out2["marcada_revisar"] is True, out2


if __name__ == "__main__":
    test_detalhe_e_resumo_marcada_false_texto_nao_marca()
    test_responder_so_resposta_nao_inventa_marcada()
    print("S-678 OK")
