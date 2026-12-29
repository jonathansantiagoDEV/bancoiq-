"""S-547: card de revisao (ItemRevisao) legado com campo de texto
fora de tipo (tipo/ref/titulo/disciplina/topico BLOB/int de coluna
antiga sem tipo forte) derrubava Hoje/detalhe na serializacao:
_item_out devolvia os bytes crus (TypeError no JSON). E erro em
questao com statement/subject BLOB derrubava registrar_erro no
corrigir_disciplina. S-532 cobriu a etapa do card — os textos
ficaram.

Nao-texto vale vazio (card sem rotulo provavel, disciplina
A classificar), sem apagar o card. Card/questao bons seguem iguais.
"""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s547-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, ItemRevisao, Question  # noqa: E402
from app.services import cockpit  # noqa: E402

AGORA = datetime(2026, 12, 29, 12, 0)


def test_item_out_texto_sujo_degrada_so_ele():
    sujo = ItemRevisao(id=1, tipo=b"erro", ref=b"7", titulo=b"Titulo",
                       disciplina=123, topico=b"Art. 5", etapa=1,
                       vencimento=AGORA, concluido=False)
    out = cockpit._item_out(sujo)
    json.dumps(out, allow_nan=False)
    assert out["tipo"] == "" and out["ref"] == "", out
    assert out["titulo"] == "" and out["disciplina"] == "", out
    assert out["topico"] == "", out
    assert out["etapa"] == 1 and out["intervalo_dias"] == 3, out
    bom = ItemRevisao(id=2, tipo="erro", ref="7", titulo="Titulo",
                      disciplina="Direito Constitucional",
                      topico="Art. 5", etapa=2,
                      vencimento=AGORA + timedelta(days=7),
                      concluido=False)
    out = cockpit._item_out(bom)
    assert out["tipo"] == "erro" and out["ref"] == "7", out
    assert out["disciplina"] == "Direito Constitucional", out


def test_registrar_erro_questao_nao_texto_nao_derruba():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    q = Question(owner_id="user:547", subject="Direito Constitucional",
                 topic="Art. 5", statement="Enunciado?",
                 option_a="A", option_b="B", option_c="C",
                 option_d="D", option_e="E", correct_option="A",
                 answer_verified=True)
    db.add(q)
    db.commit()
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE questions SET statement = X'4142',"
            " subject = X'4142', topic = X'4142' WHERE id = :q"),
            {"q": q.id})
    db.expire_all()
    q = db.get(Question, q.id)
    cockpit.registrar_erro(db, "user:547", q, AGORA)
    db.commit()
    item = db.query(ItemRevisao).filter_by(owner_id="user:547").one()
    out = cockpit._item_out(item)
    json.dumps(out, allow_nan=False)
    assert out["titulo"] == "", out
    assert out["disciplina"] == "A classificar", out
    assert out["ref"] == str(q.id), out


if __name__ == "__main__":
    test_item_out_texto_sujo_degrada_so_ele()
    test_registrar_erro_questao_nao_texto_nao_derruba()
    print("S-547 OK")
