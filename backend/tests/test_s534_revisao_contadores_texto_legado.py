"""S-534: linha legada de revisao_espacada com contadores fora de
tipo (erros/acertos_seguidos em texto "abc"/"xyz" de coluna
antiga sem tipo forte) derrubava o registro da resposta:
registrar_resultado somava o campo cru ((erros or 0) + 1 =
TypeError com texto) e a fila devolvia o texto cru onde a tela
espera numero. S-520 cobriu etapa NULL — os contadores ficaram.

Texto numerico vale como numero (padrao S-509/S-520); lixo vale
0 (nenhum erro/acerto provavel), sem apagar a linha. Contador
bom segue somando igual.
"""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s534-")
os.environ.setdefault("DATABASE_URL", "sqlite:///" + _tmp + "/t.db")
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, Question, RevisaoEspacada  # noqa: E402
from app.services import revisao  # noqa: E402

AGORA = datetime(2026, 12, 29, 12, 0)


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    ids = []
    for enunciado, erros, acertos in (("Enunciado sujo?", 0, 0),
                                      ("Enunciado bom?", 3, 2)):
        q = Question(owner_id="user:534",
                     subject="Direito Constitucional", topic="Art. 5",
                     statement=enunciado, option_a="A", option_b="B",
                     option_c="C", option_d="D", option_e="E",
                     correct_option="A", answer_verified=True)
        db.add(q)
        db.commit()
        db.add(RevisaoEspacada(
            owner_id="user:534", question_id=q.id, etapa=0,
            vencimento=AGORA - timedelta(days=1),
            acertos_seguidos=acertos, erros=erros, concluida=False))
        db.commit()
        ids.append(q.id)
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE revisao_espacada SET erros = 'abc',"
            " acertos_seguidos = 'xyz' WHERE question_id = :q"),
            {"q": ids[0]})
    db.expire_all()
    return db, ids


def test_fila_contadores_sujos_degradam_so_eles():
    db, (suja, boa) = _db()
    fila = revisao.fila(db, "user:534", AGORA)
    json.dumps(fila, allow_nan=False)
    por_id = {q["id"]: q for q in fila["questoes"]}
    assert por_id[suja]["erros"] == 0, fila
    assert por_id[suja]["acertos_seguidos"] == 0, fila
    assert por_id[boa]["erros"] == 3, fila
    assert por_id[boa]["acertos_seguidos"] == 2, fila


def test_registro_contadores_sujos_nao_derruba():
    db, (suja, boa) = _db()
    # erro na linha suja: lixo vale 0, soma 1 e volta p/ amanha
    out = revisao.registrar_resultado(db, "user:534", suja, False, AGORA)
    assert out["etapa"] == 0 and out["concluida"] is False, out
    linha = db.query(RevisaoEspacada).filter_by(question_id=suja).one()
    assert linha.erros == 1, linha.erros
    assert linha.acertos_seguidos == 0, linha.acertos_seguidos
    # acerto vencido na linha boa: contador bom soma igual (2 -> 3)
    out = revisao.registrar_resultado(db, "user:534", boa, True, AGORA)
    assert out["etapa"] == 1, out
    linha = db.query(RevisaoEspacada).filter_by(question_id=boa).one()
    assert linha.acertos_seguidos == 3, linha.acertos_seguidos
    assert linha.erros == 3, linha.erros


if __name__ == "__main__":
    test_fila_contadores_sujos_degradam_so_eles()
    test_registro_contadores_sujos_nao_derruba()
    print("S-534 OK")
