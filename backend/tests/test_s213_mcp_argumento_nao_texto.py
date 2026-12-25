"""S-213 varredura 2026-12-24: MCP sem argumento malformado.

_ferramenta_questoes fazia bool(args["incluir_gabarito"]): a IA do
aluno mandando "false" (texto) recebia o gabarito mesmo assim, e
disciplina/assunto/texto em lista/dict viravam o repr "['...']" no
filtro, zerando a busca. lei_seca_ler idem em chave/artigo (repr na
mensagem de erro). Campo nao-texto vale vazio, como S-204..S-212;
gabarito so com true explicito; artigo numerico inteiro continua
valendo (IA manda 5 em vez de "5").
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import mcp_connector
from app.models import Base, LegalText, Question, User


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    user = User(email="teste@example.com", name="Teste",
                password_hash="x")
    db.add(user)
    db.flush()
    db.add(Question(owner_id=f"user:{user.id}",
                    subject="Direito Constitucional",
                    topic="Fundamentais", nivel="medio",
                    statement="Questao sobre direitos?",
                    option_a="certa", option_b="b", option_c="c",
                    option_d="d", option_e="e", correct_option="A",
                    answer_verified=True, needs_review=False,
                    arquivada=False, explanation="comentario"))
    db.add(LegalText(owner_id=mcp_connector.OWNER_BASE, key="cf88",
                     url="https://exemplo.invalid/cf",
                     content="Art. 5 Todos sao iguais.\nArt. 6 Direitos."))
    db.commit()
    return db, user


def test_incluir_gabarito_false_texto_nao_expoe():
    db, user = _db()
    for falso in ("false", "False", "0", ["true"], {"v": True}, 0):
        out = mcp_connector._ferramenta_questoes(
            db, user, {"incluir_gabarito": falso})
        assert out["total_retornado"] == 1, (falso, out)
        assert "gabarito" not in out["questoes"][0], (falso, out)
    for verdadeiro in (True, "true", "True"):
        out = mcp_connector._ferramenta_questoes(
            db, user, {"incluir_gabarito": verdadeiro})
        assert out["questoes"][0]["gabarito"] == "A", (verdadeiro, out)


def test_filtro_nao_texto_vale_vazio_sem_repr():
    db, user = _db()
    out = mcp_connector._ferramenta_questoes(db, user, {
        "disciplina": ["Direito Constitucional"],
        "assunto": {"a": "Fundamentais"}, "texto": 123})
    assert out["total_retornado"] == 1, out
    out = mcp_connector._ferramenta_questoes(
        db, user, {"disciplina": "Constitucional"})
    assert out["total_retornado"] == 1, out


def test_lei_chave_artigo_nao_texto_sem_repr():
    db, user = _db()
    try:
        mcp_connector._ferramenta_lei_ler(db, user, {"chave": ["cf88"]})
        raise AssertionError("chave em lista nao pode ler a norma")
    except ValueError as exc:
        assert "[" not in str(exc), exc
    out = mcp_connector._ferramenta_lei_ler(
        db, user, {"chave": "cf88", "artigo": 5})
    assert out["artigo"] == "5" and "Art. 5" in out["texto"], out
    out = mcp_connector._ferramenta_lei_ler(
        db, user, {"chave": "cf88", "artigo": ["5"]})
    assert out["artigo"] is None, out
