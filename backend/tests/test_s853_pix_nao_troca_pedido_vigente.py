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

def test_pix_de_renovacao_nao_troca_pedido_vigente():
    # Assinatura vigente (pedido ped1). A renovacao gera um pix
    # novo (ped2, mesma assinatura) ainda nao pago: o evento nao
    # concede nada, mas sobrescrevia o order_id da linha. Depois
    # o reembolso do pedido que pagou (ped1, sem subscription_id
    # no payload) caia em "outra compra" (S-743) e era ignorado:
    # acesso reembolsado continuava liberado.
    db, u = nova_db()
    comercial.processar_webhook(db, payload(
        "order_approved", order_id="ped1", subscription_id="ass1",
        Subscription={"customer_access": {
            "access_until": "2999-01-01T00:00:00Z",
            "has_access": True}}))
    assert comercial.tem_acesso(db, u) is True
    comercial.processar_webhook(db, payload(
        "pix_created", order_id="ped2", subscription_id="ass1"))
    linha = comercial.acesso_do_email(db, u.email)
    assert linha.order_id == "ped1", linha.order_id
    assert linha.subscription_id == "ass1", linha.subscription_id
    assert comercial.tem_acesso(db, u) is True
    # Controle: reembolso do pedido vigente revoga.
    comercial.processar_webhook(db, payload(
        "order_refunded", order_id="ped1"))
    assert comercial.tem_acesso(db, u) is False
