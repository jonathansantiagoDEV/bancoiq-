"""S-641: needs_review/arquivada legados em texto ("true" de
coluna antiga sem tipo forte) nao casavam o isnot(True) do SQL
('true' IS NOT 1 e verdade no SQLite): questao em curadoria/
arquivada entrava em GET /questions e /questions/sessao com
gabarito, para resolver como se estivesse pronta. S-631
corrigiu fila de revisao/montar simulado e S-629 o MCP — a
lista e a sessao do main ficaram.

Flag afirmativa explicita (true/1/sim pelo CAST p/ texto)
exclui; negativa/NULL/lixo segue como hoje (isnot True), sem
apagar questao nem esconder a boa legada em texto "false".
"""
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s641-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import main  # noqa: E402
from app.models import Base, Question  # noqa: E402


def _db(dono):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    ids = []
    for enunciado in ("Em curadoria?", "Arquivada?", "Boa?"):
        q = Question(owner_id=dono, subject="Direito Constitucional",
                     topic="Art. 5", statement=enunciado,
                     option_a="A", option_b="B", option_c="C",
                     option_d="D", option_e="E", correct_option="A",
                     answer_verified=True, needs_review=False,
                     arquivada=False)
        db.add(q)
        db.flush()
        ids.append(q.id)
    db.commit()
    with engine.begin() as conn:
        conn.execute(text("UPDATE questions SET needs_review='true'"
                          " WHERE id=:i"), {"i": ids[0]})
        conn.execute(text("UPDATE questions SET arquivada=' True '"
                          " WHERE id=:i"), {"i": ids[1]})
        conn.execute(text("UPDATE questions SET needs_review='false',"
                          " arquivada='false' WHERE id=:i"),
                     {"i": ids[2]})
    db.expire_all()
    return db, ids


def test_lista_fora_curadoria_arquivada_texto():
    db, ids = _db("user:641")
    linhas = main.list_questions(None, filtros={}, preset="",
                                 aluno="user:641", db=db)
    assert [q.id for q in linhas] == [ids[2]], linhas


def test_sessao_fora_curadoria_arquivada_texto():
    db, ids = _db("aluno:aparelho-s641")
    pedido = SimpleNamespace(headers={}, client=None)
    sessao = main.questions_sessao(
        pedido, filtros={}, tamanho=0, embaralhar=False, modo="all",
        preset="", aluno="aparelho-s641", authorization="", db=db)
    assert [q.id for q in sessao] == [ids[2]], sessao


if __name__ == "__main__":
    test_lista_fora_curadoria_arquivada_texto()
    test_sessao_fora_curadoria_arquivada_texto()
    print("S-641 OK")
