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

def test_reembolso_de_pedido_antigo_nao_derruba_compra_nova():
    db = nova_db(); u = usuario(db)
    comercial.processar_webhook(db, payload("order_approved", order_id="pedido-novo"))
    assert comercial.tem_acesso(db, u) is True
    # Reembolso/chargeback de OUTRO pedido (compra antiga) nao pode
    # revogar a compra vigente gravada na linha.
    comercial.processar_webhook(db, payload("order_refunded", order_id="pedido-antigo"))
    assert comercial.tem_acesso(db, u) is True
    comercial.processar_webhook(db, payload("chargeback", order_id="pedido-antigo-2"))
    assert comercial.tem_acesso(db, u) is True
    # O reembolso do pedido vigente revoga.
    comercial.processar_webhook(db, payload("order_refunded", order_id="pedido-novo"))
    assert comercial.tem_acesso(db, u) is False

def test_aprovado_fora_de_ordem_apos_reembolso_do_mesmo_pedido_nao_relibera():
    db = nova_db(); u = usuario(db)
    comercial.processar_webhook(db, payload("order_refunded", order_id="pedido-x"))
    comercial.processar_webhook(db, payload("order_approved", order_id="pedido-x"))
    assert comercial.tem_acesso(db, u) is False
