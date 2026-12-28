"""S-364: MCP ignorava o aluno:<id> vinculado a conta (LocalClaim).

O S-304 ja reconheceu que dado gravado deslogado no aparelho
vinculado e da conta (exporta/apaga na LGPD), mas as ferramentas
MCP so olhavam user:<id>: progresso zerado, erro recente sumido e
questao pessoal do aparelho fora da busca, mesmo com a chave da
propria conta. Vinculo de OUTRA conta nunca entra (fail-closed).
"""
import os, sys, tempfile, types
from datetime import datetime, timedelta
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-b1-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["SEED_ACERVO"] = "false"; os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app import mcp_connector
from app.models import (Attempt, Base, LocalClaim, Question,
                        RevisaoEspacada, SessaoEstudo)


def _db():
    engine = create_engine("sqlite://"); Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def _questao(dono, enunciado):
    return Question(owner_id=dono, subject="Direito Constitucional",
                    topic="Direitos", correct_option="A", option_a="a",
                    option_b="b", statement=enunciado,
                    needs_review=False, arquivada=False,
                    answer_verified=True)


def test_mcp_inclui_aluno_vinculado_e_nao_o_alheio():
    db = _db()
    local = "aluno:aparelhob1"
    alheio = "aluno:aparelhob2"
    q_local = _questao(local, "Questao pessoal do aparelho B1?")
    q_alheia = _questao(alheio, "Questao pessoal alheia B1?")
    db.add_all([q_local, q_alheia]); db.flush()
    db.add_all([
        LocalClaim(local_id=local, user_id=361),
        LocalClaim(local_id=alheio, user_id=999),
        Attempt(owner_id=local, question_id=q_local.id,
                selected_option="B", is_correct=False),
        Attempt(owner_id=alheio, question_id=q_alheia.id,
                selected_option="B", is_correct=False),
        RevisaoEspacada(owner_id=local, question_id=q_local.id,
                        concluida=False,
                        vencimento=datetime.utcnow() - timedelta(days=1)),
        SessaoEstudo(owner_id=local, client_id="sessao-b1",
                     duracao_segundos=3600),
    ])
    db.commit()
    user = types.SimpleNamespace(id=361, concurso_json="")

    progresso = mcp_connector._ferramenta_progresso(db, user, {})
    assert progresso["respostas"] == 1, progresso
    assert progresso["revisoes_vencidas"] == 1, progresso
    assert progresso["minutos_estudo_registrados"] == 60, progresso

    erros = mcp_connector._ferramenta_erros(db, user, {})
    assert [e["id"] for e in erros["erros"]] == [q_local.id], erros

    busca = mcp_connector._ferramenta_questoes(
        db, user, {"texto": "pessoal"})
    assert [q["id"] for q in busca["questoes"]] == [q_local.id], busca
