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
    db = sessionmaker(bind=eng)()
    u = User(email="comprador@exemplo.com", name="Teste",
             password_hash="x", email_verificado=True)
    db.add(u); db.commit(); db.refresh(u)
    return db, u

def payload(evento, order_id, **extra):
    p = {"webhook_event_type": evento, "order_id": order_id,
         "Customer": {"email": "comprador@exemplo.com"}}
    p.update(extra)
    return p

def test_cancelamento_fora_de_ordem_apos_reembolso_nao_relibera():
    # subscription_canceled gerado ANTES do reembolso (snapshot com
    # access_until futuro e has_access=true) mas entregue DEPOIS
    # dele sobrescrevia "reembolsado" p/ "ativo": quem foi
    # reembolsado voltava a ter acesso. Estado terminal so sai
    # com compra nova de verdade (controle no fim).
    db, u = nova_db()
    comercial.processar_webhook(db, payload("order_approved", "ped1"))
    assert comercial.tem_acesso(db, u) is True
    comercial.processar_webhook(db, payload("order_refunded", "ped1"))
    assert comercial.tem_acesso(db, u) is False
    comercial.processar_webhook(db, payload(
        "subscription_canceled", "ped1",
        Subscription={"customer_access": {
            "access_until": "2999-01-01T00:00:00Z",
            "has_access": True}}))
    assert comercial.tem_acesso(db, u) is False
    # Compra nova aprovada continua liberando (nao tranca o dono).
    comercial.processar_webhook(db, payload("order_approved", "ped2"))
    assert comercial.tem_acesso(db, u) is True

def test_pix_e_renovacao_sem_prazo_nao_apagam_o_reembolso():
    # pix_created fora de ordem (e renovacao de assinatura sem
    # prazo provado) sobrescreviam "reembolsado" p/ "sem_acesso":
    # o guarda pos-reembolso (S-743) deixava de reconhecer o
    # pedido e um replay do aprovado com access_until diferente
    # (chave de idempotencia diferente) reliberava o reembolsado.
    db, u = nova_db()
    comercial.processar_webhook(db, payload("order_approved", "ped1"))
    comercial.processar_webhook(db, payload("order_refunded", "ped1"))
    comercial.processar_webhook(db, payload("pix_created", "ped1"))
    comercial.processar_webhook(db, payload("subscription_renewed", "ped1"))
    assert comercial.tem_acesso(db, u) is False
    comercial.processar_webhook(db, payload(
        "order_approved", "ped1",
        Subscription={"customer_access": {
            "access_until": "2999-01-01T00:00:00Z",
            "has_access": True}}))
    assert comercial.tem_acesso(db, u) is False
