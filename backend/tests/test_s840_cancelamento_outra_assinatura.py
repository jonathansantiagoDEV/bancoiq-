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

def test_cancelamento_de_outra_assinatura_nao_encurta_vitalicio():
    # S-743 comparava assinatura com assinatura e pedido com
    # pedido: compra unica vigente (so order_id, sem prazo) x
    # cancelamento de OUTRA assinatura (so subscription_id, sem
    # order_id) nao casava em nenhuma natureza e caia como "mesma
    # compra" -- o access_until dela encurtava o vitalicio (e, ja
    # vencido, revogava). Ids presentes dos dois lados sem nenhum
    # casamento = outra compra.
    db, u = nova_db()
    comercial.processar_webhook(db, payload(
        "order_approved", order_id="pedido-unico"))
    assert comercial.tem_acesso(db, u) is True
    r = comercial.processar_webhook(db, payload(
        "subscription_canceled", subscription_id="assinatura-outra",
        Subscription={"customer_access": {
            "access_until": "2999-01-01T00:00:00Z",
            "has_access": True}}))
    assert r.get("ignorado") == "outra_compra", r
    linha = comercial.acesso_do_email(db, u.email)
    assert linha.order_id == "pedido-unico", linha.order_id
    assert not linha.subscription_id, linha.subscription_id
    assert comercial.status_acesso(db, u)["acesso_ate"] is None
    assert comercial.tem_acesso(db, u) is True
    # Controle: reembolso do pedido vigente continua revogando.
    comercial.processar_webhook(db, payload(
        "order_refunded", order_id="pedido-unico"))
    assert comercial.tem_acesso(db, u) is False
