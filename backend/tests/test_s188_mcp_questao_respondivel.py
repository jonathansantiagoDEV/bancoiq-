"""S-188 varredura 2026-12-24: MCP so devolve questao respondivel.

_ferramenta_questoes so filtrava needs_review/arquivada e
correct_option nao-nulo: questao legada nunca revalidada com
gabarito fora de A-E ("F"/" "), gabarito em alternativa vazia ou
enunciado vazio saia para a IA do aluno como questao resolvivel,
e com incluir_gabarito o gabarito invalido ia como verdade
(mesma classe S-182/S-183/S-185/S-186/S-187). Em _ferramenta_erros
o mesmo gabarito invalido de questao "conferida" tambem saia.
Agora: questoes so com respondível (minuscula normaliza);
erros mantem o historico, mas gabarito invalido fica oculto
com aviso, dado intacto.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import mcp_connector
from app.models import Attempt, Base, Question, User

_CASOS = [
    {},                                        # valida
    {"correct_option": "a"},                   # minuscula
    {"correct_option": "F"},                   # fora de A-E
    {"correct_option": " "},                   # espaco
    {"correct_option": "E", "option_e": "  "},  # alt do gabarito vazia
    {"statement": "   "},                      # sem enunciado
    {"correct_option": None},                  # sem gabarito
]


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    user = User(email="teste@example.com", name="Teste",
                password_hash="x")
    db.add(user)
    db.flush()
    ids = []
    for i, kw in enumerate(_CASOS, start=1):
        base = dict(owner_id=f"user:{user.id}",
                    subject="Direito Constitucional",
                    topic="Fundamentais", nivel="medio",
                    statement=f"Questao {i} sobre direitos?",
                    option_a="certa", option_b="b", option_c="c",
                    option_d="d", option_e="e", correct_option="A",
                    answer_verified=True, needs_review=False,
                    arquivada=False, explanation="comentario")
        base.update(kw)
        q = Question(**base)
        db.add(q)
        db.flush()
        ids.append(q.id)
        db.add(Attempt(owner_id=f"user:{user.id}", question_id=q.id,
                       selected_option="B", is_correct=False))
    db.commit()
    return db, user, ids


def test_mcp_questoes_so_respondivel():
    db, user, ids = _db()
    out = mcp_connector._ferramenta_questoes(
        db, user, {"limite": 30, "incluir_gabarito": True})
    retornadas = {q["id"]: q for q in out["questoes"]}
    assert set(retornadas) == {ids[0], ids[1]}, retornadas.keys()
    assert retornadas[ids[0]]["gabarito"] == "A"
    assert retornadas[ids[1]]["gabarito"] == "A"  # minuscula normaliza
    assert out["total_retornado"] == 2


def test_mcp_erros_oculta_gabarito_invalido():
    db, user, ids = _db()
    out = mcp_connector._ferramenta_erros(db, user, {"limite": 30})
    por_id = {e["id"]: e for e in out["erros"]}
    assert por_id[ids[0]]["gabarito"] == "A"
    assert por_id[ids[1]]["gabarito"] == "A"
    for invalida in ids[2:]:
        assert "gabarito" not in por_id[invalida], por_id[invalida]
        assert "aviso" in por_id[invalida]
