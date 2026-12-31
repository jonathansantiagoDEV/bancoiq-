import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from datetime import datetime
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

def test_data_extrema_com_fuso_nao_estoura():
    # _sem_tz do comercial nao tinha o try/except que o auth ganhou
    # no S-757: access_until aware perto do fim/inicio do calendario
    # estourava OverflowError no astimezone (500 no webhook/gate).
    assert comercial._data_utc("9999-12-31T23:00:00-03:00") == datetime.max
    assert comercial._data_utc("0001-01-01T00:30:00+03:00") == datetime.min

def test_webhook_com_access_until_extremo_libera_sem_500():
    db = nova_db(); u = usuario(db)
    r = comercial.processar_webhook(db, {
        "webhook_event_type": "subscription_renewed",
        "subscription_id": "sub-1",
        "Customer": {"email": u.email},
        "Subscription": {"customer_access": {
            "access_until": "9999-12-31T23:00:00-03:00",
            "has_access": True}}})
    assert r.get("status") == "ativo", r
    assert comercial.tem_acesso(db, u) is True
    assert comercial.status_acesso(db, u)["acesso_liberado"] is True

def test_webhook_com_access_until_no_inicio_do_calendario_nao_libera():
    db = nova_db(); u = usuario(db)
    r = comercial.processar_webhook(db, {
        "webhook_event_type": "subscription_renewed",
        "subscription_id": "sub-2",
        "Customer": {"email": u.email},
        "Subscription": {"customer_access": {
            "access_until": "0001-01-01T00:30:00+03:00",
            "has_access": True}}})
    assert r.get("ok") is True, r
    # Prazo no passado remoto: sem acesso, mas sem estourar.
    assert comercial.tem_acesso(db, u) is False
    # Admin segue liberado independente de prazo/compra.
    admin = usuario(db, "admin@exemplo.com")
    assert comercial.tem_acesso(db, admin) is True
