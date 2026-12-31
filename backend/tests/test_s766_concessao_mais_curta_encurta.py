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

def renovado(ate, sub="sub-1", has_access=True):
    return payload("subscription_renewed", subscription_id=sub,
        Subscription={"customer_access": {"access_until": ate,
                                          "has_access": has_access}})

def test_renovacao_antiga_futura_mais_curta_nao_encurta_prazo_vigente():
    db = nova_db(); u = usuario(db)
    comercial.processar_webhook(db, renovado("2027-03-01T00:00:00Z"))
    assert comercial.tem_acesso(db, u) is True
    # Renovacao anterior (ainda futura, mas mais curta) chegando fora
    # de ordem nao pode encurtar o periodo ja pago ate marco --
    # S-755 so cobria concessao ja vencida, nao a mais curta.
    comercial.processar_webhook(db, renovado("2027-02-01T00:00:00Z"))
    assert comercial.tem_acesso(db, u) is True
    linha = comercial.acesso_do_email(db, u.email)
    assert linha.acesso_ate.isoformat().startswith("2027-03-01"), linha.acesso_ate
    # Concessao mais longa continua estendendo normalmente.
    comercial.processar_webhook(db, renovado("2027-04-01T00:00:00Z"))
    linha = comercial.acesso_do_email(db, u.email)
    assert linha.acesso_ate.isoformat().startswith("2027-04-01"), linha.acesso_ate

def test_assinatura_futura_nao_derruba_pagamento_unico_sem_prazo():
    db = nova_db(); u = usuario(db)
    comercial.processar_webhook(db, payload("order_approved",
                                            order_id="pedido-unico"))
    assert comercial.tem_acesso(db, u) is True
    # Assinatura posterior com prazo nao transforma o acesso sem
    # prazo (pagamento unico, S-737) em acesso com vencimento.
    comercial.processar_webhook(
        db, renovado("2027-02-01T00:00:00Z", sub="sub-nova"))
    assert comercial.tem_acesso(db, u) is True
    linha = comercial.acesso_do_email(db, u.email)
    assert linha.acesso_ate is None, linha.acesso_ate

def test_has_access_falso_da_propria_compra_continua_revogando():
    # A guarda da concessao mais curta nao pode proteger a propria
    # compra quando customer_access diz sem acesso (S-756).
    db = nova_db(); u = usuario(db)
    comercial.processar_webhook(db, renovado("2027-03-01T00:00:00Z"))
    assert comercial.tem_acesso(db, u) is True
    comercial.processar_webhook(
        db, renovado("2027-02-01T00:00:00Z", has_access=False))
    assert comercial.tem_acesso(db, u) is False
