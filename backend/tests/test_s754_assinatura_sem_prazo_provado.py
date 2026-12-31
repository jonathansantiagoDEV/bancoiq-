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

def test_renovacao_com_prazo_ilegivel_nao_vira_vitalicio():
    db = nova_db(); u = usuario(db)
    comercial.processar_webhook(db, payload(
        "subscription_renewed", subscription_id="sub-1",
        Subscription={"customer_access": {"access_until": "lixo",
                                          "has_access": True}}))
    # Prazo presente mas ilegivel nao e "sem prazo" (padrao S-744):
    # assinatura nao pode virar acesso vitalicio.
    assert comercial.tem_acesso(db, u) is False
    # Evento valido posterior libera normalmente.
    comercial.processar_webhook(db, payload(
        "subscription_renewed", subscription_id="sub-1",
        Subscription={"customer_access": {
            "access_until": "2027-02-01T00:00:00Z", "has_access": True}}))
    assert comercial.tem_acesso(db, u) is True

def test_assinatura_sem_access_until_nao_vira_vitalicio():
    db = nova_db(); u = usuario(db)
    comercial.processar_webhook(db, payload(
        "subscription_renewed", subscription_id="sub-1",
        Subscription={"customer_access": {"has_access": True}}))
    assert comercial.tem_acesso(db, u) is False
    # Trial idem, mesmo sem bloco Subscription no payload.
    db2 = nova_db(); u2 = usuario(db2)
    comercial.processar_webhook(db2, payload(
        "subscription_trial_started", subscription_id="sub-2"))
    assert comercial.tem_acesso(db2, u2) is False

def test_pagamento_unico_sem_assinatura_segue_sem_prazo_e_admin_liberado():
    # Decisao registrada S-737: order_approved sem Subscription e
    # pagamento unico sem prazo; admin nunca depende de compra.
    db = nova_db(); u = usuario(db)
    comercial.processar_webhook(db, payload("order_approved",
                                            order_id="pedido-1"))
    assert comercial.tem_acesso(db, u) is True
    admin = usuario(db, email="admin@exemplo.com", verificado=False)
    assert comercial.tem_acesso(db, admin) is True
