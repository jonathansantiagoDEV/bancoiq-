"""S-557: simulado entregue legado com campo numerico fora de
tipo (nota/acertos/total em texto lixo, nota_maxima em BLOB,
tempo_usado negativo/texto de coluna antiga sem tipo forte)
saia cru no resumo/detalhe/historico: BLOB derrubava o JSON e
texto/negativo iam para a tela onde ela espera numero. S-533
cobriu a duracao e S-545 o desconto da entrega — a leitura do
resultado ficou.

Texto numerico vale como numero (padrao S-509/S-533); lixo vale
None (sem inventar nota/contagem); tempo usado clampado em
0..duracao da prova. Prova boa segue igual.
"""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s557-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, Question, Simulado, SimuladoQuestao  # noqa: E402
from app.services import simulado as sim  # noqa: E402

AGORA = datetime(2026, 12, 29, 12, 0)


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    q = Question(owner_id="user:557", subject="Direito Constitucional",
                 topic="Art. 5", statement="Questao?", option_a="A",
                 option_b="B", option_c="C", option_d="D", option_e="E",
                 correct_option="A", answer_verified=True)
    db.add(q)
    db.commit()
    ids = []
    for entregue in (AGORA, AGORA - timedelta(days=1)):
        s = Simulado(owner_id="user:557", status="entregue",
                     iniciado_em=entregue - timedelta(hours=1),
                     prazo_em=entregue + timedelta(hours=2),
                     entregue_em=entregue, duracao_segundos=10800,
                     tempo_usado_segundos=3600, nota=1, nota_maxima=1,
                     acertos_gerais=1, total_gerais=1,
                     acertos_especificos=0, total_especificos=0)
        db.add(s)
        db.commit()
        db.add(SimuladoQuestao(simulado_id=s.id, question_id=q.id, ordem=1,
                               bloco="gerais", peso=1, resposta="A",
                               acertou=True))
        db.commit()
        ids.append(s.id)
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE simulados SET nota = 'abc', nota_maxima = X'4142',"
            " acertos_gerais = 'xyz', total_gerais = 'abc',"
            " acertos_especificos = -2, tempo_usado_segundos = -999"
            " WHERE id = :i"), {"i": ids[0]})
        conn.execute(text(
            "UPDATE simulados SET tempo_usado_segundos = 'abc'"
            " WHERE id = :i"), {"i": ids[1]})
    db.expire_all()
    return db, ids


def test_resumo_numerico_sujo_degrada_so_ele():
    db, (sujo, bom) = _db()
    detalhe = sim.detalhe(db, db.get(Simulado, sujo), AGORA)
    json.dumps(detalhe, allow_nan=False)
    for campo in ("nota", "nota_maxima", "acertos_gerais", "total_gerais",
                  "acertos_especificos"):
        assert detalhe[campo] is None, (campo, detalhe[campo])
        assert detalhe["resultado"][campo] is None, (campo, detalhe)
    assert detalhe["tempo_usado_segundos"] == 0, detalhe
    assert detalhe["resultado"]["tempo_usado_segundos"] == 0, detalhe
    assert detalhe["total_especificos"] == 0, detalhe
    historico = {h["id"]: h for h in sim.historico(db, "user:557")}
    json.dumps(historico, allow_nan=False)
    assert historico[sujo]["nota"] is None, historico
    # tempo em texto lixo vale None; nota boa da outra prova intacta
    assert historico[bom]["tempo_usado_segundos"] is None, historico
    assert historico[bom]["nota"] == 1, historico
    assert historico[bom]["nota_maxima"] == 1, historico
    assert historico[bom]["acertos_gerais"] == 1, historico


if __name__ == "__main__":
    test_resumo_numerico_sujo_degrada_so_ele()
    print("S-557 OK")
