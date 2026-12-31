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

from sqlalchemy import text
def test_prazo_legado_em_texto_vencido_nao_vira_sem_prazo():
    db = nova_db(); u = usuario(db)
    db.execute(text("INSERT INTO acesso_comercial (email,status,acesso_ate,origem,subscription_id,order_id,atualizado_em) "
                    "VALUES (:e,'ativo','2020-01-01 00:00:00','kiwify','','',CURRENT_TIMESTAMP)"), {"e": u.email})
    db.commit(); db.expunge_all(); u = db.query(User).first()
    assert comercial.tem_acesso(db, u) is False

def test_status_blob_e_prazo_texto_futuro_liberam_pagante():
    db = nova_db(); u = usuario(db)
    db.execute(text("INSERT INTO acesso_comercial (email,status,acesso_ate,origem,subscription_id,order_id,atualizado_em) "
                    "VALUES (:e,CAST('ativo' AS BLOB),'2999-01-01 00:00:00','kiwify','','',CURRENT_TIMESTAMP)"), {"e": u.email})
    db.commit(); db.expunge_all(); u = db.query(User).first()
    assert comercial.tem_acesso(db, u) is True

def test_prazo_ilegivel_nao_vira_sem_prazo():
    db = nova_db(); u = usuario(db)
    db.execute(text("INSERT INTO acesso_comercial (email,status,acesso_ate,origem,subscription_id,order_id,atualizado_em) "
                    "VALUES (:e,'ativo','lixo','kiwify','','',CURRENT_TIMESTAMP)"), {"e": u.email})
    db.commit(); db.expunge_all(); u = db.query(User).first()
    assert comercial.tem_acesso(db, u) is False
