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

def usuario(db, email="comprador@exemplo.com"):
    u = User(email=email, name="Teste", password_hash="x", email_verificado=True)
    db.add(u); db.commit(); db.refresh(u); return u

def payload(evento, email="comprador@exemplo.com", **kw):
    p = {"webhook_event_type": evento, "Customer": {"email": email}}
    p.update(kw); return p

def test_order_id_float_integral_e_o_mesmo_pedido():
    # _id_payload so aceitava str/int: order_id numerico em float
    # (123.0) virava "" -- sem chave de idempotencia e sem o guarda
    # pos-reembolso do S-743, replay do aprovado reliberava depois
    # do reembolso do mesmo pedido.
    db = nova_db(); u = usuario(db)
    comercial.processar_webhook(db, payload("order_approved", order_id=123.0))
    assert comercial.tem_acesso(db, u) is True
    linha = comercial.acesso_do_email(db, u.email)
    assert linha.order_id == "123", linha.order_id
    comercial.processar_webhook(db, payload("order_refunded", order_id="123"))
    assert comercial.tem_acesso(db, u) is False
    # Replay do aprovado, em qualquer tipo numerico, nao relibera.
    comercial.processar_webhook(db, payload("order_approved", order_id=123))
    assert comercial.tem_acesso(db, u) is False
    comercial.processar_webhook(db, payload("order_approved", order_id=123.0))
    assert comercial.tem_acesso(db, u) is False

def test_order_id_bool_e_nan_nao_viram_id():
    # bool e subclasse de int: order_id=true virava o id "True" e
    # colidia na idempotencia com um pedido de id "True" de verdade;
    # NaN (json.loads aceita) idem se virasse "nan".
    db = nova_db(); u = usuario(db)
    comercial.processar_webhook(db, payload("order_approved", order_id=True))
    assert comercial.tem_acesso(db, u) is True
    linha = comercial.acesso_do_email(db, u.email)
    assert linha.order_id != "True", linha.order_id
    comercial.processar_webhook(db, payload("order_refunded", order_id="pedido-x"))
    assert comercial.tem_acesso(db, u) is False
    # Pedido legitimo de id "True" nao e duplicado do bool anterior.
    comercial.processar_webhook(db, payload("order_approved", order_id="True"))
    assert comercial.tem_acesso(db, u) is True
    db2 = nova_db(); u2 = usuario(db2)
    comercial.processar_webhook(
        db2, payload("order_approved", order_id=float("nan")))
    linha2 = comercial.acesso_do_email(db2, u2.email)
    assert linha2.order_id != "nan", linha2.order_id
