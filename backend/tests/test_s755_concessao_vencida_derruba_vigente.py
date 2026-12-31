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

def aprovado(ate, order_id="pedido-novo"):
    return payload("order_approved", order_id=order_id,
                   Subscription={"customer_access": {
                       "access_until": ate, "has_access": True}})

def test_aprovado_antigo_vencido_nao_derruba_acesso_vigente():
    db = nova_db(); u = usuario(db)
    comercial.processar_webhook(db, aprovado("2027-02-01T00:00:00Z"))
    assert comercial.tem_acesso(db, u) is True
    # Aprovado fora de ordem de compra antiga, ja vencido: nao pode
    # encurtar o prazo vigente nem trocar os ids da compra atual
    # (revogar e papel de reembolso/cancelamento, nao de concessao).
    comercial.processar_webhook(
        db, aprovado("2020-01-01T00:00:00Z", order_id="pedido-antigo"))
    assert comercial.tem_acesso(db, u) is True
    linha = comercial.acesso_do_email(db, u.email)
    assert linha.order_id == "pedido-novo"
    assert linha.acesso_ate.isoformat().startswith("2027-02-01")

def test_renovacao_vencida_ou_malformada_nao_derruba_vitalicio():
    db = nova_db(); u = usuario(db)
    comercial.processar_webhook(db, payload("order_approved",
                                            order_id="pedido-unico"))
    assert comercial.tem_acesso(db, u) is True
    comercial.processar_webhook(db, payload(
        "subscription_renewed", subscription_id="sub-antiga",
        Subscription={"customer_access": {
            "access_until": "2020-01-01T00:00:00Z", "has_access": True}}))
    assert comercial.tem_acesso(db, u) is True
    comercial.processar_webhook(db, payload(
        "subscription_renewed", subscription_id="sub-antiga",
        Subscription={"customer_access": {"access_until": "lixo",
                                          "has_access": True}}))
    assert comercial.tem_acesso(db, u) is True

def test_concessao_futura_nova_continua_estendendo():
    db = nova_db(); u = usuario(db)
    comercial.processar_webhook(db, aprovado("2027-02-01T00:00:00Z"))
    comercial.processar_webhook(db, payload(
        "subscription_renewed", subscription_id="sub-1",
        Subscription={"customer_access": {
            "access_until": "2027-03-01T00:00:00Z", "has_access": True}}))
    assert comercial.tem_acesso(db, u) is True
    linha = comercial.acesso_do_email(db, u.email)
    assert linha.acesso_ate.isoformat().startswith("2027-03-01")
