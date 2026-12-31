import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import unicodedata
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.config import settings
settings.admin_emails = "admin@exemplo.com"
from app.database import Base
from app.models import AcessoComercial, User, WebhookEvento
from app.services import auth as auth_svc, comercial

NFC = unicodedata.normalize("NFC", "josé@exemplo.com")
NFD = unicodedata.normalize("NFD", "josé@exemplo.com")
assert NFC != NFD  # mesmo e-mail visual, bytes diferentes

def nova_db():
    eng = create_engine("sqlite://")
    Base.metadata.create_all(eng, tables=[User.__table__, AcessoComercial.__table__, WebhookEvento.__table__])
    return sessionmaker(bind=eng)()

def usuario(db, email):
    u = User(email=email, name="Teste", password_hash="x", email_verificado=True)
    db.add(u); db.commit(); db.refresh(u); return u

def test_normalizar_email_unifica_nfc_nfd():
    # Cadastro digitado num teclado/sistema pode vir decomposto
    # (NFD) e a compra composta (NFC), ou o contrario: sem
    # normalizar, sao contas/e-mails diferentes p/ o banco.
    assert auth_svc.normalizar_email(NFD) == NFC
    assert auth_svc.normalizar_email("  " + NFD.upper() + " ") == NFC

def test_compra_nfd_libera_conta_nfc():
    db = nova_db(); u = usuario(db, NFC)
    r = comercial.processar_webhook(db, {
        "webhook_event_type": "order_approved", "order_id": "pedido-1",
        "Customer": {"email": NFD}})
    assert r.get("status") == "ativo", r
    assert comercial.tem_acesso(db, u) is True

def test_linha_legada_nfd_casa_com_conta_nfc():
    db = nova_db(); u = usuario(db, NFC)
    db.add(AcessoComercial(email=NFD, status="ativo", origem="kiwify"))
    db.commit()
    assert comercial.tem_acesso(db, u) is True
    # Conta sem compra continua sem acesso.
    outro = usuario(db, "outro@exemplo.com")
    assert comercial.tem_acesso(db, outro) is False

def test_admin_em_nfd_reconhece_conta_nfc():
    db = nova_db()
    admin_nfc = unicodedata.normalize("NFC", "josé-admin@exemplo.com")
    u = usuario(db, admin_nfc)
    antigo = settings.admin_emails
    settings.admin_emails = unicodedata.normalize("NFD", "josé-admin@exemplo.com")
    try:
        assert comercial.eh_admin(db, u) is True
        assert comercial.tem_acesso(db, u) is True
    finally:
        settings.admin_emails = antigo
