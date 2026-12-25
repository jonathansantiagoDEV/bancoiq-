"""S-246 GRAVE: LGPD exportar/excluir ignorava pedidos Spider-gerador.

O pedido da Lei seca guarda user_id + trecho exato no body da
AgentTask (sender=site-spider-gerador) e a entrega na
AgentResponse. Exportar nao trazia e excluir a conta deixava os
dois para tras: dado pessoal orfao e, com reuso de id, o pedido
podia aparecer para uma conta nova com o mesmo id.

Regra: pedido Spider da conta entra na exportacao (com respostas)
e sai na exclusao; pedido de outra conta e tarefa de outro sender
(mengao/spider) nao sao tocados.
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s246-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.agents import AgentResponse, AgentTask  # noqa: E402
from app.database import Base, SessionLocal, engine  # noqa: E402
from app.lgpd import router  # noqa: E402
from app.models import User  # noqa: E402
from app.services import auth as auth_svc  # noqa: E402

Base.metadata.create_all(bind=engine)
app = FastAPI()
app.include_router(router)
client = TestClient(app)

db = SessionLocal()
ana = User(email="ana@exemplo.com", name="Ana",
           password_hash=auth_svc.hash_senha("senha-da-ana"))
bia = User(email="bia@exemplo.com", name="Bia",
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
                         "trecho": trecho}))


t_ana = _pedido(ana.id, "trecho secreto da Ana", "s246-ana")
t_bia = _pedido(bia.id, "trecho da Bia", "s246-bia")
t_mengao = AgentTask(
    sender="mengao", idempotency_key="s246-mengao", type="correction",
    title="tarefa do mengao", status="pending",
    body=json.dumps({"user_id": ana.id, "trecho": "nao e pedido"}))
db.add_all([t_ana, t_bia, t_mengao])
db.flush()
db.add_all([
    AgentResponse(task_id=t_ana.id, author="spider", kind="entrega",
                  body='{"questions": []}'),
    AgentResponse(task_id=t_bia.id, author="spider", kind="entrega",
                  body='{"questions": []}'),
])
db.commit()
ids = (t_ana.id, t_bia.id, t_mengao.id)
token_ana, _ = auth_svc.criar_sessao(db, ana)
db.close()
H_ANA = {"Authorization": f"Bearer {token_ana}"}


def test_exportar_traz_pedido_spider_da_conta():
    r = client.get("/auth/meus-dados", headers=H_ANA)
    assert r.status_code == 200, r.text
    corpo = r.json()
    pedidos = corpo["dados"]["pedidos_spider"]
    assert len(pedidos) == 1, pedidos
    assert pedidos[0]["id"] == ids[0]
    assert "trecho secreto da Ana" in json.dumps(pedidos)
    assert pedidos[0]["respostas"], pedidos
    assert corpo["contagens"]["pedidos_spider"] == 1
    assert "trecho da Bia" not in r.text
    assert "nao e pedido" not in r.text


def test_excluir_apaga_pedido_spider_da_conta():
    r = client.post("/auth/minha-conta/excluir",
                    json={"confirmacao": "EXCLUIR",
                          "senha": "senha-da-ana"},
                    headers=H_ANA)
    assert r.status_code == 200, r.text
    assert r.json()["apagados"]["pedidos_spider"] == 1, r.text
    db = SessionLocal()
    restantes = {t.id for t in db.query(AgentTask).all()}
    assert restantes == {ids[1], ids[2]}, restantes
    assert db.query(AgentResponse).filter_by(task_id=ids[0]).count() == 0
    assert db.query(AgentResponse).filter_by(task_id=ids[1]).count() == 1
    db.close()
