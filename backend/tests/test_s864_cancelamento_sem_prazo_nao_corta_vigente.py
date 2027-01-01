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
    Base.metadata.create_all(
        eng, tables=[User.__table__, AcessoComercial.__table__,
                     WebhookEvento.__table__])
    db = sessionmaker(bind=eng)()
    u = User(email="comprador@exemplo.com", name="Teste",
             password_hash="x", email_verificado=True)
    db.add(u); db.commit(); db.refresh(u)
    return db, u

def payload(evento, **kw):
    p = {"webhook_event_type": evento,
         "Customer": {"email": "comprador@exemplo.com"}}
    p.update(kw); return p

def test_cancelamento_sem_access_until_nao_corta_periodo_pago():
    # Assinatura paga ate 2999. O cancelamento da renovacao chega
    # SEM customer_access/access_until (payload enxuto): sem prova
    # do fim do periodo pago, o handler caia no else e gravava
    # cancelado com acesso_ate=agora -- quem pagou perdia na hora
    # o periodo ja pago (a doc: cancelamento mantem ate
    # access_until; S-754 ja nao inventa prazo na concessao).
    db, u = nova_db()
    comercial.processar_webhook(db, payload(
        "order_approved", order_id="ped1", subscription_id="ass1",
        Subscription={"customer_access": {
            "access_until": "2999-01-01T00:00:00Z",
            "has_access": True}}))
    assert comercial.tem_acesso(db, u) is True
    comercial.processar_webhook(db, payload(
        "subscription_canceled", order_id="ped1",
        subscription_id="ass1"))
    assert comercial.tem_acesso(db, u) is True
    # Controle: cancelamento COM access_until no passado encerra.
    comercial.processar_webhook(db, payload(
        "subscription_canceled", order_id="ped1",
        subscription_id="ass1",
        Subscription={"customer_access": {
            "access_until": "2020-01-01T00:00:00Z",
            "has_access": True}}))
    assert comercial.tem_acesso(db, u) is False
