"""S-315: detalhe_topico escolhia a "ultima" tentativa pela ordem de
chegada (id), nao pela data da resposta — mesma classe do S-247 em
revisao.garantir_fila.

Acerto de ontem gravado antes + erro de ha 10 dias sincronizado
depois (id maior) ressuscitava erro ja superado em erros_ids/
sessao_ids; e erros_recentes ordenava por id, pondo o erro antigo
tardio como o mais recente. Correcao: ultima por (created_at, id)
maximo por questao (created_at None = minimo, como garantir_fila)
e erros_recentes na mesma ordem decrescente.
"""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models import Attempt, Base, Question
from app.services import cockpit

AGORA = datetime(2026, 12, 26, 12, 0, 0)
DONO = "aluno:s315"


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    qs = []
    for nome in ("superada", "erro", "nova", "erro-pela-data"):
        q = Question(owner_id=DONO, subject="Direito Constitucional",
                     topic="Direitos Fundamentais", nivel="medio",
                     correct_option="A", option_a="certa", option_b="b",
                     statement=f"Questao {nome} do topico?")
        db.add(q)
        qs.append(q)
    db.flush()
    superada, erro, nova, erro_data = qs
    # ordem de INSERCAO (id) de proposito fora da ordem das datas:
    tentativas = [
        # acerto de ontem da superada, gravado primeiro
        Attempt(owner_id=DONO, question_id=superada.id, is_correct=True,
                created_at=AGORA - timedelta(days=1)),
        # erro de ha 2 dias (ultima de verdade da questao "erro")
        Attempt(owner_id=DONO, question_id=erro.id, is_correct=False,
                created_at=AGORA - timedelta(days=2)),
        # erro de ha 10 dias da superada, sincronizado depois (id maior)
        Attempt(owner_id=DONO, question_id=superada.id, is_correct=False,
                created_at=AGORA - timedelta(days=10)),
        # erro de ontem da erro-pela-data, gravado antes do acerto velho
        Attempt(owner_id=DONO, question_id=erro_data.id, is_correct=False,
                created_at=AGORA - timedelta(days=1)),
        # acerto de ha 10 dias sincronizado depois (id maior)
        Attempt(owner_id=DONO, question_id=erro_data.id, is_correct=True,
                created_at=AGORA - timedelta(days=10)),
    ]
    db.add_all(tentativas)
    db.commit()
    return db, superada, erro, nova, erro_data


def test_ultima_tentativa_pela_data_nao_pela_chegada():
    db, superada, erro, nova, erro_data = _db()
    detalhe = cockpit.detalhe_topico(
        db, DONO, "Direito Constitucional", "Direitos Fundamentais",
        agora=AGORA)
    assert detalhe is not None
    # erro superado nao ressuscita; erro pela data nao some
    assert detalhe["erros_ids"] == [erro.id, erro_data.id], detalhe["erros_ids"]
    # sessao: erros primeiro, depois nova, depois o resto (superada)
    assert detalhe["sessao_ids"] == [erro.id, erro_data.id, nova.id,
                                     superada.id], detalhe["sessao_ids"]
    print("test_ultima_tentativa_pela_data_nao_pela_chegada OK")


def test_erros_recentes_pela_data_nao_pela_chegada():
    db, superada, erro, nova, erro_data = _db()
    detalhe = cockpit.detalhe_topico(
        db, DONO, "Direito Constitucional", "Direitos Fundamentais",
        agora=AGORA)
    ordem = [e["question_id"] for e in detalhe["erros_recentes"]]
    # ontem (erro-pela-data) > ha 2 dias (erro) > ha 10 dias (superada),
    # mesmo o erro antigo tendo id maior que os dois primeiros
    assert ordem == [erro_data.id, erro.id, superada.id], ordem
    print("test_erros_recentes_pela_data_nao_pela_chegada OK")


if __name__ == "__main__":
    test_ultima_tentativa_pela_data_nao_pela_chegada()
    test_erros_recentes_pela_data_nao_pela_chegada()
