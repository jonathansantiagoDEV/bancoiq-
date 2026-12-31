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

from app.models import PasswordResetToken
from app.services import auth as auth_svc

def test_conta_sem_email_provado_nao_herda_compra_do_email():
    db = nova_db()
    # Estranho pre-cadastra (senha, sem provar) o e-mail que outra
    # pessoa usou na compra: nao pode ganhar o acesso pago.
    estranho = usuario(db, verificado=False)
    comercial.processar_webhook(db, payload("order_approved", order_id="pedido-1"))
    assert comercial.tem_acesso(db, estranho) is False
    # Admin segue sempre liberado, mesmo sem verificacao.
    admin = usuario(db, email="admin@exemplo.com", verificado=False)
    assert comercial.tem_acesso(db, admin) is True
    # Quem provou o e-mail (Google/reset) acessa.
    estranho.email_verificado = True; db.commit()
    assert comercial.tem_acesso(db, estranho) is True

def test_redefinir_senha_prova_o_email():
    db = nova_db(); u = usuario(db, verificado=False)
    Base.metadata.create_all(db.bind, tables=[PasswordResetToken.__table__])
    from app.models import AuthSession
    Base.metadata.create_all(db.bind, tables=[AuthSession.__table__])
    token = auth_svc.criar_token_reset(db, u)
    assert auth_svc.redefinir_senha(db, token, "senha-nova-123") is True
    db.refresh(u)
    assert u.email_verificado is True
