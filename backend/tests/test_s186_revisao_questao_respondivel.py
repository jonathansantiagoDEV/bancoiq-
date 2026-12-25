"""S-186 varredura 2026-12-24: fila de revisao so questao respondivel.

revisao.fila so filtrava needs_review/arquivada. Questao legada
nunca revalidada com gabarito fora de A-E ("F"/" "/ausente),
gabarito em alternativa vazia ou enunciado vazio ficava vencida
para sempre: responder vira is_correct=None (S-183) e a fila
nunca avanca nem conclui (mesma classe do S-182 simulado,
S-183 offline e S-185 sessao, na revisao espacada). Gabarito
minusculo ("a") e respondivel e continua na fila. A linha da
fila e o dado ficam intactos; concluidas usa o mesmo filtro
(consistencia do S-177) e excluidas_invalidas e aditivo.
"""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models import Base, Question, RevisaoEspacada
from app.services import revisao

AGORA = datetime(2026, 12, 24, 21, 38, 0)

_CASOS = [
    {},  # valida vencida
    {"statement": "Gabarito minusculo?", "correct_option": "a"},
    {"statement": "Gabarito fora de A-E?", "correct_option": "F"},
    {"statement": "Gabarito espaco?", "correct_option": " "},
    {"statement": "Sem gabarito?", "correct_option": None},
    {"statement": "Gabarito em alternativa vazia?",
     "correct_option": "E", "option_e": "   "},
    {"statement": "   "},
    # valida, mas ainda nao vencida (proxima)
    {"statement": "Valida futura?"},
    # invalida concluida: nao conta em concluidas
    {"statement": "Invalida concluida?", "correct_option": "F"},
    # valida concluida: conta
    {"statement": "Valida concluida?"},
]


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    qs = []
    for kw in _CASOS:
        base = dict(owner_id="dono", subject="Direito Constitucional",
                    topic="Fundamentais", nivel="medio",
                    statement="Questao valida sobre direitos?",
                    option_a="certa", option_b="b", option_c="c",
                    option_d="d", option_e="e", correct_option="A",
                    answer_verified=True, needs_review=False)
        base.update(kw)
        qs.append(Question(**base))
    db.add_all(qs)
    db.flush()
    for i, q in enumerate(qs):
        concluida = i >= 8
        venc = AGORA + timedelta(days=2) if i == 7 \
            else AGORA - timedelta(days=1)
        db.add(RevisaoEspacada(owner_id="dono", question_id=q.id,
                               etapa=3 if concluida else 0,
                               vencimento=venc, erros=1,
                               acertos_seguidos=4 if concluida else 0,
                               concluida=concluida))
    db.commit()
    return db


def test_fila_exclui_questao_impossivel():
    db = _db()
    fila = revisao.fila(db, "dono", agora=AGORA)
    assert [q["statement"] for q in fila["questoes"]] == [
        "Questao valida sobre direitos?", "Gabarito minusculo?"], fila
    assert fila["vencidas"] == 2, fila
    assert [q["statement"] for q in fila["proximas"]] == [
        "Valida futura?"], fila
    assert fila["total_fila"] == 3, fila
    assert fila["concluidas"] == 1, fila
    assert fila["excluidas_invalidas"] == 6, fila
    # dado intacto: as linhas da fila continuam no banco
    assert db.query(RevisaoEspacada).count() == len(_CASOS)
    print("test_fila_exclui_questao_impossivel OK")
