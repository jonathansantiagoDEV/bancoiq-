"""S-569: item legado do simulado (ordem/bloco/peso/resposta
fora de tipo, BLOB/texto de coluna antiga sem tipo forte) saia
cru na leitura: BLOB derrubava o detalhe no JSON. S-545
normalizou o item na entrega e S-557 os numeros da prova — a
leitura do item ficou. marcada_revisar em texto afirmativo/
negativo tambem normaliza no helper (bool('false') marcava).

Texto numerico vale como numero e caixa/espaco normaliza
(padrao S-545); lixo degrada so ele (ordem/resposta None, bloco
vazio, peso o do bloco quando conhecido, marcada False), sem
apagar item nem inventar resposta. Item bom segue igual.
"""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s569-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import (Base, Question, Simulado,  # noqa: E402
                        SimuladoQuestao)
from app.services import simulado as sim  # noqa: E402

AGORA = datetime(2026, 12, 29, 12, 0)


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    qids = []
    for enunciado in ("Questao suja?", "Questao boa?"):
        q = Question(owner_id="user:569",
                     subject="Direito Constitucional", topic="Art. 5",
                     statement=enunciado, option_a="A", option_b="B",
                     option_c="C", option_d="D", option_e="E",
                     correct_option="A", answer_verified=True)
        db.add(q)
        db.commit()
        qids.append(q.id)
    s = Simulado(owner_id="user:569", status="entregue",
                 iniciado_em=AGORA - timedelta(hours=1),
                 prazo_em=AGORA + timedelta(hours=2),
                 entregue_em=AGORA, duracao_segundos=10800,
                 tempo_usado_segundos=3600, nota=2, nota_maxima=3,
                 acertos_gerais=1, total_gerais=1,
                 acertos_especificos=1, total_especificos=1)
    db.add(s)
    db.commit()
    db.add(SimuladoQuestao(simulado_id=s.id, question_id=qids[0], ordem=1,
                           bloco="gerais", peso=1, resposta="A",
                           marcada_revisar=False, acertou=True))
    db.add(SimuladoQuestao(simulado_id=s.id, question_id=qids[1], ordem=2,
                           bloco="especificos", peso=2, resposta="A",
                           marcada_revisar=True, acertou=True))
    db.commit()
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE simulado_questoes SET ordem = X'4142',"
            " bloco = X'4142', peso = 'abc', resposta = X'4142',"
            " marcada_revisar = 0"
            " WHERE simulado_id = :s AND question_id = :q"),
            {"s": s.id, "q": qids[0]})
        conn.execute(text(
            "UPDATE simulado_questoes SET ordem = '2',"
            " bloco = ' Especificos ', peso = '2', resposta = ' a ',"
            " marcada_revisar = 'true'"
            " WHERE simulado_id = :s AND question_id = :q"),
            {"s": s.id, "q": qids[1]})
        conn.execute(text(
            "UPDATE simulados SET status = X'4142' WHERE id = :s"),
            {"s": s.id})
    db.expire_all()
    return db, s.id, qids


def test_marcada_legado_texto_nao_marca_no_bool_cru():
    assert sim._marcada_legado("false") is False
    assert sim._marcada_legado("lixo") is False
    assert sim._marcada_legado("true") is True
    assert sim._marcada_legado(True) is True


def test_detalhe_item_sujo_degrada_so_ele():
    db, sid, qids = _db()
    detalhe = sim.detalhe(db, db.get(Simulado, sid), AGORA)
    json.dumps(detalhe, allow_nan=False)
    assert detalhe["status"] == "", detalhe
    por_id = {q["id"]: q for q in detalhe["questoes"]}
    suja, boa = por_id[qids[0]], por_id[qids[1]]
    assert suja["ordem"] is None and suja["bloco"] == "", suja
    assert suja["peso"] is None and suja["resposta"] is None, suja
    assert suja["marcada_revisar"] is False, suja
    # caixa/espaco/texto numerico do item bom normaliza, nao some
    assert boa["ordem"] == 2 and boa["bloco"] == "especificos", boa
    assert boa["peso"] == 2 and boa["resposta"] == "A", boa
    assert boa["marcada_revisar"] is True, boa
    # contagens pela leitura normalizada: so a boa respondeu/marcou
    assert detalhe["respondidas"] == 1, detalhe
    assert detalhe["em_branco"] == 1, detalhe
    assert detalhe["marcadas_revisar"] == 1, detalhe


if __name__ == "__main__":
    test_marcada_legado_texto_nao_marca_no_bool_cru()
    test_detalhe_item_sujo_degrada_so_ele()
    print("S-569 OK")
