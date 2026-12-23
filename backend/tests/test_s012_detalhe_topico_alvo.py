"""S-012: abrir UM topico nao agrega o acervo/historico inteiro.

Antes: detalhe_topico chamava _dados_topicos completo — enunciado
inteiro de todas as questoes, todas as tentativas e todas as revisoes
do dono — para mostrar um topico (fila item 3: "topico trava >30s").
Agora: enunciado so pelo prefixo de 400 chars (corrigir_disciplina so
le "Disciplina - Topico -") e, com alvo, tentativas/revisoes filtradas
pelos ids do topico. Resultado do detalhe tem que ser o mesmo da lista.
"""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models import Attempt, Base, Question, RevisaoEspacada
from app.services import cockpit

AGORA = datetime(2026, 12, 22, 12, 0, 0)


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    # alvo: contaminada (subject errado, prefixo manda) + enunciado longo
    alvo = Question(
        owner_id="dono", subject="Direito Administrativo", topic="Atos",
        correct_option="A", nivel="medio",
        statement=("Direito Constitucional - Direitos fundamentais - "
                   + "x" * 5000))
    db.add(alvo)
    db.flush()
    db.add(Attempt(owner_id="dono", question_id=alvo.id, is_correct=True,
                   created_at=AGORA - timedelta(days=1)))
    db.add(RevisaoEspacada(owner_id="dono", question_id=alvo.id, etapa=0,
                           vencimento=AGORA + timedelta(days=2), erros=1,
                           concluida=False))
    # ruido: muitos outros topicos com tentativas/revisoes
    for i in range(30):
        q = Question(owner_id="dono", subject="Direito Administrativo",
                     topic=f"Outro {i}", correct_option="A", nivel="medio",
                     statement="y" * 3000)
        db.add(q)
        db.flush()
        db.add(Attempt(owner_id="dono", question_id=q.id, is_correct=False,
                       created_at=AGORA))
        db.add(RevisaoEspacada(owner_id="dono", question_id=q.id, etapa=0,
                               vencimento=AGORA - timedelta(days=1),
                               erros=1, concluida=False))
    db.commit()
    return db


def test_detalhe_igual_lista_e_prefixo_manda():
    db = _db()
    lista = cockpit.listar_topicos(db, "dono", agora=AGORA)["topicos"]
    da_lista = [t for t in lista
                if t["disciplina"] == "Direito Constitucional"]
    assert len(da_lista) == 1, lista
    assert da_lista[0]["topico"] == "Direitos fundamentais", da_lista
    detalhe = cockpit.detalhe_topico(
        db, "dono", "Direito Constitucional", "Direitos fundamentais",
        agora=AGORA)
    assert detalhe is not None
    for campo in ("questoes", "tentativas", "acertos", "erros",
                  "revisao_ativas", "revisao_vencidas", "proxima_revisao"):
        assert detalhe[campo] == da_lista[0][campo], (campo, detalhe)
    assert detalhe["questoes"] == 1 and detalhe["acertos"] == 1, detalhe
    assert detalhe["revisao_vencidas"] == 0, detalhe
    print("test_detalhe_igual_lista_e_prefixo_manda OK")


def test_topico_inexistente_none():
    db = _db()
    assert cockpit.detalhe_topico(
        db, "dono", "Direito Constitucional", "Nao existe",
        agora=AGORA) is None
    print("test_topico_inexistente_none OK")


if __name__ == "__main__":
    test_detalhe_igual_lista_e_prefixo_manda()
    test_topico_inexistente_none()
