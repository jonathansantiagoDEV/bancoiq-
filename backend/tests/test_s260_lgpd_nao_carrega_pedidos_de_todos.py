"""S-260: LGPD carregava pedidos Spider de TODAS as contas.

_pedidos_spider lia toda AgentTask sender=site-spider-gerador
(body com trecho de ate 90 mil caracteres) e filtrava o dono em
Python: exportar/contar/excluir de uma conta carregava o trecho
de todo mundo na memoria. Correcao: pre-filtro no SQL pelo
user_id gravado no body (formato do json.dumps do pedido) e
conferencia exata em Python nos candidatos — trecho que cita
o padrao nao vira pedido alheio, e pedido legitimo (id numerico
ou texto) segue entrando.
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s260-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"

from sqlalchemy import event  # noqa: E402

from app.agents import AgentTask  # noqa: E402
from app.database import Base, SessionLocal, engine  # noqa: E402
from app.lgpd import _pedidos_spider  # noqa: E402
from app.models import User  # noqa: E402
from app.services import auth as auth_svc  # noqa: E402

Base.metadata.create_all(bind=engine)
db = SessionLocal()
ana = User(email="ana260@exemplo.com", name="Ana",
           password_hash=auth_svc.hash_senha("senha-da-ana"))
bia = User(email="bia260@exemplo.com", name="Bia",
           password_hash=auth_svc.hash_senha("senha-da-bia"))
db.add_all([ana, bia])
db.commit()
db.refresh(ana)
db.refresh(bia)


def _pedido(user_id, trecho, chave):
    return AgentTask(
        sender="site-spider-gerador", idempotency_key=chave,
        type="question", title="Gerar questoes Spider", status="done",
        body=json.dumps({"kind": "gerar_questoes_lei",
                         "user_id": user_id, "lei": "cf88",
                         "trecho": trecho}, ensure_ascii=False))


db.add_all([
    _pedido(ana.id, "trecho da Ana", "s260-ana"),
    _pedido(str(ana.id), "trecho da Ana id texto", "s260-ana-txt"),
    # trecho da Bia cita o padrao da Ana: nao pode virar pedido dela
    _pedido(bia.id, f'lei cita "user_id": {ana.id}, no texto',
            "s260-bia"),
    _pedido(999999, "trecho de outra conta", "s260-outra"),
])
db.commit()


def test_so_pedidos_da_conta():
    got = [t.idempotency_key for t in _pedidos_spider(db, ana.id)]
    assert got == ["s260-ana", "s260-ana-txt"], got
    got = [t.idempotency_key for t in _pedidos_spider(db, bia.id)]
    assert got == ["s260-bia"], got


def test_sql_filtra_antes_de_carregar():
    consultas = []

    def _ouvir(conn, cursor, statement, parameters, context, executemany):
        if "agent_tasks" in statement and statement.strip().upper(
        ).startswith("SELECT"):
            consultas.append(statement)

    event.listen(engine, "before_cursor_execute", _ouvir)
    try:
        _pedidos_spider(db, ana.id)
    finally:
        event.remove(engine, "before_cursor_execute", _ouvir)
    assert consultas, "nenhuma consulta a agent_tasks"
    # a consulta precisa filtrar pelo body no SQL, nao trazer tudo
    assert any("body" in q.lower() and "like" in q.lower()
               for q in consultas), consultas


if __name__ == "__main__":
    test_so_pedidos_da_conta()
    test_sql_filtra_antes_de_carregar()
    print("s260 ok")
