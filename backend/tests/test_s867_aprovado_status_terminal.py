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

def test_aprovado_com_order_status_reembolsado_nao_libera():
    # Snapshot fora de ordem: o order_approved (re)chega com o
    # order_status ATUAL do pedido ja reembolsado/chargeback. O
    # handler so olhava order_status no subscription_canceled e
    # liberava sem prazo quem ja tinha o dinheiro de volta --
    # inclusive por cima de linha terminal de outra compra
    # (guarda S-816 so via has_access falso).
    for status in ("refunded", "chargeback"):
        db, u = nova_db()
        comercial.processar_webhook(db, payload(
            "order_approved", order_id="ped1",
            order_status=status))
        assert comercial.tem_acesso(db, u) is False, status
    # Controle: aprovado pago de verdade libera; e o mesmo evento
    # terminal de OUTRA compra nao derruba o vigente (S-756).
    db, u = nova_db()
    comercial.processar_webhook(db, payload(
        "order_approved", order_id="ped1", order_status="paid"))
    assert comercial.tem_acesso(db, u) is True
    comercial.processar_webhook(db, payload(
        "order_approved", order_id="ped2", order_status="refunded"))
    assert comercial.tem_acesso(db, u) is True
    # Terminal da propria compra vigente revoga.
    comercial.processar_webhook(db, payload(
        "subscription_renewed", order_id="ped1",
        order_status="chargeback",
        Subscription={"customer_access": {
            "access_until": "2999-01-01T00:00:00Z",
            "has_access": True}}))
    assert comercial.tem_acesso(db, u) is False
