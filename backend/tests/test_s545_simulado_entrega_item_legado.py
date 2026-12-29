"""S-545: item legado do simulado derrubava a entrega inteira:
bloco com caixa/espaco (" Gerais ") estourava KeyError em
acertos[bloco], peso/total/nota_maxima em texto lixo ("abc" de
coluna antiga sem tipo forte) estouravam a soma do desconto da
invalida, e resposta " a " gravava tentativa com selected_option
fora da letra. S-522 cobriu campo nao-texto da questao e S-533 a
duracao — o item da entrega ficou.

Bloco normaliza caixa/espaco (desconhecido nao derruba nem inventa
bloco), peso/total lixo vale o peso do bloco/0 no desconto,
resposta vale a letra A-E normalizada ou branco. Prova boa igual.
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s545-")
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

AGORA = datetime(2026, 12, 29, 12, 0)


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    qids = []
    for enunciado, gabarito in (("Questao gerais?", "A"),
                                ("Questao invalida?", "F")):
        q = Question(owner_id="user:545",
                     subject="Direito Constitucional", topic="Art. 5",
                     statement=enunciado, option_a="A", option_b="B",
                     option_c="C", option_d="D", option_e="E",
                     correct_option=gabarito, answer_verified=True)
        db.add(q)
        db.commit()
        qids.append(q.id)
    s = Simulado(owner_id="user:545", status="em_andamento",
                 iniciado_em=AGORA - timedelta(hours=1),
                 prazo_em=AGORA + timedelta(hours=2),
                 duracao_segundos=10800, total_gerais=1,
                 total_especificos=1, nota_maxima=3)
    db.add(s)
    db.commit()
    db.add(SimuladoQuestao(simulado_id=s.id, question_id=qids[0],
                           ordem=1, bloco=" Gerais ", peso=1,
                           resposta=" a "))
    db.add(SimuladoQuestao(simulado_id=s.id, question_id=qids[1],
                           ordem=2, bloco="especificos", peso=2,
                           resposta="B"))
    db.commit()
    sid = s.id
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE simulado_questoes SET peso = 'abc'"
            " WHERE simulado_id = :s AND ordem = 2"), {"s": sid})
        conn.execute(text(
            "UPDATE simulados SET total_especificos = 'abc',"
            " nota_maxima = 'xyz' WHERE id = :s"), {"s": sid})
    db.expire_all()
    return db, sid, qids


def test_entrega_item_legado_nao_derruba():
    db, sid, qids = _db()
    entregue = sim.entregar(db, db.get(Simulado, sid), AGORA)
    assert entregue.status == "entregue", entregue.status
    # acerto de Gerais (peso 1) conta; invalida nao acerta nem erra
    assert entregue.acertos_gerais == 1, entregue.acertos_gerais
    assert entregue.acertos_especificos == 0
    assert entregue.nota == 1, entregue.nota
    # desconto da invalida com total/nota_maxima lixo: 0, sem crash
    assert entregue.total_gerais == 1, entregue.total_gerais
    assert entregue.total_especificos == 0, entregue.total_especificos
    assert entregue.nota_maxima == 0, entregue.nota_maxima
    tentativas = {t.question_id: t for t in db.query(Attempt).all()}
    assert tentativas[qids[0]].selected_option == "A", tentativas
    assert tentativas[qids[0]].is_correct is True
    assert tentativas[qids[1]].selected_option == "B", tentativas
    assert tentativas[qids[1]].is_correct is None


if __name__ == "__main__":
    test_entrega_item_legado_nao_derruba()
    print("S-545 OK")
