"""S-617: acertou legado em texto ("false"/"true" de coluna
antiga sem tipo forte) era lido pelo ORM como True sempre
(bool("false")) e saia cru no detalhe/resultado: erro entregue
contava acerto (100% na disciplina), sumia da lista de erros e
a questao aparecia acertada na tela. S-569 normalizou a marcada
do item e S-606 o tempo_esgotado da prova — o acertou do item
ficou (helper so nao basta: o ORM ja converteu "false" em True
antes dele, padrao S-595).

Leitura pelo CAST p/ texto + helper explicito: afirmativo vale
True, negativo vale False, resto (2, lixo, NULL) vale None —
invalida/sem acerto provavel, fora dos totais e dos erros
(classe S-263), sem apagar item nem inventar acerto.
"""
import json
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s617-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, Question, Simulado, SimuladoQuestao  # noqa: E402
from app.services import simulado as sim  # noqa: E402

AGORA = datetime(2026, 12, 30, 12, 0)
# (valor gravado, acertou esperado, correct, total, n_erros)
CASOS = (("false", False, 0, 1, 1), ("true", True, 1, 1, 0),
         (0, False, 0, 1, 1), (1, True, 1, 1, 0),
         (2, None, 0, 0, 0), ("lixo", None, 0, 0, 0),
         (None, None, 0, 0, 0))


def _db(valor):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    q = Question(owner_id="user:617", subject="Direito Constitucional",
                 topic="Art. 5", statement="Enunciado?",
                 option_a="A", option_b="B", option_c="C",
                 option_d="D", option_e="E", correct_option="A",
                 answer_verified=True)
    s = Simulado(owner_id="user:617", status="entregue",
                 iniciado_em=AGORA, prazo_em=AGORA, entregue_em=AGORA,
                 duracao_segundos=10800, tempo_usado_segundos=3600)
    db.add_all([q, s])
    db.flush()
    item = SimuladoQuestao(simulado_id=s.id, question_id=q.id, ordem=1,
                           bloco="gerais", peso=1, resposta="B",
                           acertou=False)
    db.add(item)
    db.commit()
    with engine.begin() as conn:
        conn.execute(text("UPDATE simulado_questoes SET acertou = :v"
                          " WHERE id = :i"), {"v": valor, "i": item.id})
    db.expire_all()
    return db, db.get(Simulado, s.id)


def test_acertou_texto_legado_nao_vira_acerto():
    for valor, esperado, correct, total, n_erros in CASOS:
        db, s = _db(valor)
        detalhe = sim.detalhe(db, s, AGORA)
        json.dumps(detalhe, allow_nan=False)
        questao = detalhe["questoes"][0]
        assert questao["acertou"] is esperado, (valor, questao)
        resultado = detalhe["resultado"]
        assert len(resultado["erros"]) == n_erros, (valor, resultado)
        if total:
            disc = resultado["por_disciplina"][0]
            assert disc["correct"] == correct, (valor, disc)
            assert disc["total"] == total, (valor, disc)
            assert disc["accuracy"] == (100 if correct else 0)
        else:
            assert resultado["por_disciplina"] == [], (valor, resultado)
        if n_erros:
            assert resultado["erros"][0]["acertou"] is False


if __name__ == "__main__":
    test_acertou_texto_legado_nao_vira_acerto()
    print("S-617 OK")
