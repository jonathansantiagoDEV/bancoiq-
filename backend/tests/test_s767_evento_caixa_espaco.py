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

def usuario(db, email="comprador@exemplo.com", verificado=True):
    u = User(email=email, name="Teste", password_hash="x", email_verificado=verificado)
    db.add(u); db.commit(); db.refresh(u); return u

def payload(evento, email="comprador@exemplo.com", **kw):
    p = {"webhook_event_type": evento, "Customer": {"email": email}}
    p.update(kw); return p

def test_evento_com_caixa_e_espaco_libera_quem_pagou():
    # order_status/e-mail ja normalizavam caixa/espaco; o tipo do
    # evento nao: " Order_Approved " caia em evento nao tratado e
    # o comprador pagava sem liberar (padrao S-580/S-605).
    db = nova_db(); u = usuario(db)
    r = comercial.processar_webhook(
        db, payload(" Order_Approved ", order_id="pedido-1"))
    assert r.get("ignorado") is None, r
    assert comercial.tem_acesso(db, u) is True
    # Replay com a caixa canonica e o mesmo evento: idempotente.
    r2 = comercial.processar_webhook(
        db, payload("order_approved", order_id="pedido-1"))
    assert r2.get("duplicado") is True, r2
    assert comercial.tem_acesso(db, u) is True

def test_cancelamento_com_caixa_revoga():
    db = nova_db(); u = usuario(db)
    comercial.processar_webhook(db, payload(
        "Subscription_Renewed", subscription_id="sub-1",
        Subscription={"customer_access": {
            "access_until": "2027-02-01T00:00:00Z", "has_access": True}}))
    assert comercial.tem_acesso(db, u) is True
    comercial.processar_webhook(db, payload(
        "ORDER_REFUNDED", order_id="pedido-1", subscription_id="sub-1"))
    assert comercial.tem_acesso(db, u) is False
