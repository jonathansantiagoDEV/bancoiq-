"""S-187 varredura 2026-12-24: entrega do simulado so corrige
questao respondivel.

montar() ja exclui questao impossivel (S-182), mas simulado
legado montado antes, ou gabarito editado depois de montar,
chegava em entregar() com comparacao crua
resposta == correct_option: gabarito minusculo ("a") nunca
igualava a resposta "A" (erro garantido) e gabarito fora de
A-E / alternativa do gabarito vazia / enunciado vazio virava
is_correct=False, poluindo estatistica e fila de revisao
(mesma classe do S-183 no registrar resposta). Agora:
minuscula normaliza e acerta; invalida vira is_correct=None
(sem acerto, sem erro, sem revisao), dado intacto.
"""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models import (Attempt, Base, Question, RevisaoEspacada,
                        Simulado, SimuladoQuestao)
from app.services import simulado

AGORA = datetime(2026, 12, 24, 21, 43, 0)

_CASOS = [
    # (kwargs da questao, resposta, acertou esperado)
    ({}, "A", True),                                   # valida
    ({"correct_option": "a"}, "A", True),               # minuscula
    ({"correct_option": "F"}, "A", None),               # fora de A-E
    ({"correct_option": "E", "option_e": "  "}, "E", None),  # alt vazia
    ({"statement": "   "}, "A", None),                  # sem enunciado
    ({}, "B", False),                                  # erro de verdade
    ({}, None, False),                                 # branco = erro
]


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    sim = Simulado(owner_id="dono", status="em_andamento",
                   iniciado_em=AGORA - timedelta(hours=1),
                   prazo_em=AGORA + timedelta(hours=2),
                   total_gerais=len(_CASOS), total_especificos=0)
    db.add(sim)
    db.flush()
    for i, (kw, resposta, _esperado) in enumerate(_CASOS, start=1):
        base = dict(owner_id="dono", subject="Direito Constitucional",
                    topic="Fundamentais", nivel="medio",
                    statement=f"Questao {i} sobre direitos?",
                    option_a="certa", option_b="b", option_c="c",
                    option_d="d", option_e="e", correct_option="A",
                    answer_verified=True, needs_review=False)
        base.update(kw)
        q = Question(**base)
        db.add(q)
        db.flush()
        db.add(SimuladoQuestao(simulado_id=sim.id, question_id=q.id,
                               ordem=i, bloco="gerais", peso=1,
                               resposta=resposta))
    db.commit()
    return db, sim


def test_entrega_normaliza_e_nao_pune_invalida():
    db, sim = _db()
    simulado.entregar(db, sim, agora=AGORA)
    itens = (db.query(SimuladoQuestao)
             .filter_by(simulado_id=sim.id)
             .order_by(SimuladoQuestao.ordem).all())
    assert [i.acertou for i in itens] == [e for _k, _r, e in _CASOS], \
        [i.acertou for i in itens]
    tentativas = (db.query(Attempt).order_by(Attempt.id).all())
    assert [t.is_correct for t in tentativas] == \
        [e for _k, _r, e in _CASOS]
    # so erro de verdade e branco entram na revisao (ordens 6 e 7)
    fila = db.query(RevisaoEspacada).all()
    assert sorted(f.question_id for f in fila) == \
        sorted(itens[i].question_id for i in (5, 6)), fila
    # nota: 2 acertos gerais (valida + minuscula), invalida nao pontua
    assert sim.acertos_gerais == 2, sim.acertos_gerais
    assert sim.nota == 2, sim.nota
    # dado intacto: gabarito gravado nao foi reescrito
    qs = db.query(Question).order_by(Question.id).all()
    assert qs[1].correct_option == "a"
    assert qs[2].correct_option == "F"
    # detalhe revelado mostra gabarito normalizado da minuscula
    det = simulado.detalhe(db, sim, agora=AGORA)
    assert det["questoes"][1]["correct_option"] == "A", det["questoes"][1]
    assert det["questoes"][1]["acertou"] is True
