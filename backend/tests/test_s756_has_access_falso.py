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

def com_acesso(evento, has_access, **kw):
    return payload(evento, Subscription={"customer_access": {
        "access_until": "2027-02-01T00:00:00Z",
        "has_access": has_access}}, **kw)

def test_aprovado_com_has_access_falso_nao_concede():
    # customer_access diz que o cliente NAO tem acesso (ex.: aprovado
    # fora de ordem depois do reembolso): conceder vazaria acesso.
    for falso in (False, "false", 0):
        db = nova_db(); u = usuario(db)
        comercial.processar_webhook(
            db, com_acesso("order_approved", falso, order_id="pedido-1"))
        assert comercial.tem_acesso(db, u) is False, falso
    db = nova_db(); u = usuario(db)
    comercial.processar_webhook(
        db, com_acesso("order_approved", True, order_id="pedido-1"))
    assert comercial.tem_acesso(db, u) is True

def test_cancelamento_com_has_access_falso_em_texto_revoga():
    db = nova_db(); u = usuario(db)
    comercial.processar_webhook(
        db, com_acesso("subscription_renewed", True, subscription_id="sub-1"))
    assert comercial.tem_acesso(db, u) is True
    # "false" em texto e truthy: sem tratar, o cancelamento com
    # reembolso mantinha o acesso ate o access_until futuro.
    comercial.processar_webhook(
        db, com_acesso("subscription_canceled", "false",
                       subscription_id="sub-1"))
    assert comercial.tem_acesso(db, u) is False

def test_has_access_falso_de_outra_compra_nao_derruba_vigente():
    db = nova_db(); u = usuario(db)
    comercial.processar_webhook(
        db, com_acesso("order_approved", True, order_id="pedido-novo"))
    assert comercial.tem_acesso(db, u) is True
    comercial.processar_webhook(
        db, com_acesso("order_approved", False, order_id="pedido-antigo"))
    assert comercial.tem_acesso(db, u) is True
