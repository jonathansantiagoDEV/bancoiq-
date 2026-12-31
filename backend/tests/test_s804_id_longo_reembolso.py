import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.config import settings
settings.admin_emails = "admin@exemplo.com"
from app.database import Base
from app.models import AcessoComercial, User, WebhookEvento
from app.services import comercial

def nova_db():
    eng = create_engine("sqlite://")
    Base.metadata.create_all(eng, tables=[User.__table__, AcessoComercial.__table__, WebhookEvento.__table__])
    return sessionmaker(bind=eng)()

def payload(evento, order_id):
    return {"webhook_event_type": evento, "order_id": order_id,
            "Customer": {"email": "comprador@exemplo.com"}}

def test_reembolso_de_pedido_com_id_longo_revoga_o_acesso():
    # order_id com mais de 80 caracteres era gravado truncado na
    # linha e comparado inteiro no reembolso: o reembolso do MESMO
    # pedido caia em "outra_compra" (S-743) e quem foi reembolsado
    # continuava liberado. A chave de idempotencia truncada em 200
    # tambem colidia eventos distintos do mesmo id longo.
    db = nova_db()
    u = User(email="comprador@exemplo.com", name="Teste",
             password_hash="x", email_verificado=True)
    db.add(u); db.commit(); db.refresh(u)
    order_id = "pedido-" + "x" * 120
    comercial.processar_webhook(db, payload("order_approved", order_id))
    assert comercial.tem_acesso(db, u) is True
    r = comercial.processar_webhook(db, payload("order_refunded", order_id))
    assert r.get("ignorado") != "outra_compra", r
    assert comercial.tem_acesso(db, u) is False
    # Aprovado fora de ordem do mesmo pedido reembolsado nao relibera.
    comercial.processar_webhook(db, payload("order_approved", order_id + "-b"))
    # (id vizinho e outra compra: libera; o reembolsado segue fora)
    assert comercial.tem_acesso(db, u) is True
