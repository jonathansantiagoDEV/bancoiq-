"""S-263: questao invalida (acertou=None) nao conta como erro no resultado.

Simulado legado/gabarito editado depois de montar: entregar() ja marca
acertou=None (S-187), mas _resultado() contava a invalida nos totais,
em "erros", em wrong/accuracy, _questao_out fazia bool(None)=False e
entregar() mantinha o peso dela em nota_maxima/total do bloco — nota
maxima impossivel e erro que o aluno nao cometeu. Invalida sai dos
totais/erros/wrong, acertou sai como None e o peso/total do bloco dela
e descontado na entrega (sem mexer em simulado ja entregue).
"""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.models import (Attempt, Base, Question, Simulado,  # noqa: E402
                        SimuladoQuestao)
from app.services import simulado  # noqa: E402

AGORA = datetime(2026, 12, 26, 9, 0, 0)
DONO = "aluno:teste"


def _db(itens):
    """itens: lista de (kwargs da questao, bloco, peso, resposta)."""
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    sim = Simulado(
        owner_id=DONO, status="em_andamento",
        iniciado_em=AGORA - timedelta(hours=1),
        prazo_em=AGORA + timedelta(hours=2),
        total_gerais=sum(1 for _k, b, _p, _r in itens if b == "gerais"),
        total_especificos=sum(1 for _k, b, _p, _r in itens
                              if b == "especificos"),
        nota_maxima=sum(p for _k, _b, p, _r in itens))
    db.add(sim)
    db.flush()
    for i, (kw, bloco, peso, resposta) in enumerate(itens, start=1):
        base = dict(owner_id=DONO, subject="Direito Constitucional",
                    topic="Fundamentais", nivel="superior",
                    statement=f"Questao {i} sobre direitos fundamentais?",
                    option_a="certa", option_b="b", option_c="c",
                    option_d="d", option_e="e", correct_option="A",
                    answer_verified=True, needs_review=False)
        base.update(kw)
        q = Question(**base)
        db.add(q)
        db.flush()
        db.add(SimuladoQuestao(simulado_id=sim.id, question_id=q.id,
                               ordem=i, bloco=bloco, peso=peso,
                               resposta=resposta))
    db.commit()
    return db, sim


def test_invalida_fora_do_resultado_e_da_nota_maxima():
    db, sim = _db([
        ({}, "gerais", 1, "A"),                       # valida, acertou
        ({"correct_option": "F"}, "gerais", 1, "A"),  # invalida
    ])
    simulado.entregar(db, sim, agora=AGORA)
    assert sim.nota == 1, sim.nota
    assert sim.nota_maxima == 1, sim.nota_maxima  # so o peso da valida
    assert sim.total_gerais == 1, sim.total_gerais
    tentativas = db.query(Attempt).order_by(Attempt.id).all()
    assert [t.is_correct for t in tentativas] == [True, None]

    det = simulado.detalhe(db, sim, agora=AGORA)
    assert [q["acertou"] for q in det["questoes"]] == [True, None], \
        det["questoes"]
    resultado = det["resultado"]
    assert resultado["erros"] == [], resultado["erros"]
    assert resultado["nota_maxima"] == 1
    assert resultado["total_gerais"] == 1
    (disciplina,) = resultado["por_disciplina"]
    assert disciplina["total"] == 1, disciplina
    assert disciplina["correct"] == 1, disciplina
    assert disciplina["wrong"] == 0, disciplina
    assert disciplina["accuracy"] == 100, disciplina
    (assunto,) = resultado["por_assunto"]
    assert assunto["total"] == 1 and assunto["wrong"] == 0, assunto

    # entregar de novo (ja entregue) nao desconta outra vez nem duplica
    simulado.entregar(db, sim, agora=AGORA)
    assert sim.nota_maxima == 1 and sim.total_gerais == 1
    assert db.query(Attempt).count() == 2


def test_invalida_especificos_desconta_peso2():
    db, sim = _db([
        ({}, "especificos", 2, "A"),
        ({"correct_option": "F"}, "especificos", 2, "B"),
    ])
    simulado.entregar(db, sim, agora=AGORA)
    assert sim.nota == 2, sim.nota
    assert sim.nota_maxima == 2, sim.nota_maxima
    assert sim.total_especificos == 1, sim.total_especificos
    assert sim.total_gerais == 0, sim.total_gerais


def test_erro_de_verdade_continua_erro():
    db, sim = _db([({}, "gerais", 1, "B")])  # valida, errou
    simulado.entregar(db, sim, agora=AGORA)
    assert sim.nota == 0 and sim.nota_maxima == 1
    assert sim.total_gerais == 1
    resultado = simulado.detalhe(db, sim, agora=AGORA)["resultado"]
    assert len(resultado["erros"]) == 1, resultado["erros"]
    assert resultado["erros"][0]["acertou"] is False
    (disciplina,) = resultado["por_disciplina"]
    assert disciplina["total"] == 1 and disciplina["wrong"] == 1
    assert disciplina["accuracy"] == 0


if __name__ == "__main__":
    test_invalida_fora_do_resultado_e_da_nota_maxima()
    test_invalida_especificos_desconta_peso2()
    test_erro_de_verdade_continua_erro()
    print("s263 ok")
