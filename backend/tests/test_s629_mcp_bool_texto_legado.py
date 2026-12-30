"""S-629: booleano legado em texto ("true"/"false" de coluna
antiga sem tipo forte) no MCP: progresso somava CAST p/ inteiro
(CAST('true')=0, acerto contava 0/2), revisoes_vencidas nao
casava concluida='false' no is_(False), erros_recentes nao
achava is_correct='false' e o conferida lia answer_verified=
'false' pelo ORM como True (bool("false")) — gabarito de
questao NAO verificada saia para a IA. questoes_buscar idem:
needs_review/arquivada='false' sumiam no is_(False) e
answer_verified='true' nao casava o is_(True). S-595/S-604/
S-617 corrigiram revisao/stats/simulado pelo CAST p/ texto —
o MCP ficou.

Leitura pelo CAST p/ texto + afirmativo/negativo explicito
(padrao S-595), preservando o clamp numerico do S-385;
gabarito so com verificada afirmativa e fora de curadoria/
arquivada afirmativas.
"""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s629-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import mcp_connector  # noqa: E402
from app.models import (Attempt, Base, Question, RevisaoEspacada,  # noqa: E402
                        User)

AGORA = datetime(2026, 12, 30, 12, 0)


def _questao(db, dono, enunciado, **kw):
    base = dict(owner_id=dono, subject="Direito Constitucional",
                topic="Art. 5", statement=enunciado, option_a="A",
                option_b="B", option_c="C", option_d="D", option_e="E",
                correct_option="A", explanation="Porque sim.",
                answer_verified=True, needs_review=False, arquivada=False)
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
    u = User(email="s629@e.com", name="S629", password_hash="x")
    db.add(u)
    db.flush()
    dono = f"user:{u.id}"
    q_acerto = _questao(db, dono, "Acerto?")
    q_erro = _questao(db, dono, "Erro nao verificado?")
    q_boa = _questao(db, dono, "Boa texto?")
    a_acerto = Attempt(owner_id=dono, question_id=q_acerto.id,
                       is_correct=True, selected_option="A")
    a_erro = Attempt(owner_id=dono, question_id=q_erro.id,
                     is_correct=False, selected_option="B")
    db.add_all([a_acerto, a_erro])
    rev = RevisaoEspacada(owner_id=dono, question_id=q_erro.id, etapa=0,
                          vencimento=AGORA - timedelta(days=1),
                          concluida=False)
    db.add(rev)
    db.commit()
    with engine.begin() as conn:
        conn.execute(text("UPDATE attempts SET is_correct='true'"
                          " WHERE id=:i"), {"i": a_acerto.id})
        conn.execute(text("UPDATE attempts SET is_correct='false'"
                          " WHERE id=:i"), {"i": a_erro.id})
        conn.execute(text("UPDATE revisao_espacada SET concluida='false'"
                          " WHERE id=:i"), {"i": rev.id})
        # nao verificada em texto: ORM le True, gabarito vazava
        conn.execute(text("UPDATE questions SET answer_verified='false'"
                          " WHERE id=:i"), {"i": q_erro.id})
        # boa em texto: sumia da busca no is_(False)/is_(True)
        conn.execute(text("UPDATE questions SET needs_review='false',"
                          " arquivada='false', answer_verified='true'"
                          " WHERE id=:i"), {"i": q_boa.id})
    db.expire_all()
    return db, u, q_erro, q_boa


def test_progresso_e_erros_bool_texto():
    db, u, q_erro, _q_boa = _db()
    progresso = mcp_connector._ferramenta_progresso(db, u, {})
    json.dumps(progresso, allow_nan=False)
    assert progresso["respostas"] == 2, progresso
    assert progresso["acertos"] == 1, progresso
    assert progresso["acerto_pct"] == 50, progresso
    assert progresso["revisoes_vencidas"] == 1, progresso
    erros = mcp_connector._ferramenta_erros(db, u, {})
    assert len(erros["erros"]) == 1, erros
    erro = erros["erros"][0]
    assert erro["id"] == q_erro.id, erro
    # gabarito de nao verificada nao sai, mesmo com texto 'false'
    assert "gabarito" not in erro, erro
    assert "aviso" in erro, erro


def test_questoes_buscar_bool_texto_e_null():
    db, u, _q_erro, q_boa = _db()
    out = mcp_connector._ferramenta_questoes(
        db, u, {"incluir_gabarito": True, "limite": 30})
    por_id = {q["id"]: q for q in out["questoes"]}
    assert q_boa.id in por_id, out
    assert por_id[q_boa.id]["gabarito"] == "A", por_id[q_boa.id]


if __name__ == "__main__":
    test_progresso_e_erros_bool_texto()
    test_questoes_buscar_bool_texto_e_null()
    print("S-629 OK")
