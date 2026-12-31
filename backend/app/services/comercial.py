"""S-737: acesso pago do Editalize (venda pela Kiwify, ordem do John
2026-12-30 20:52: fechar visitante, conta presa ao e-mail da compra,
1 sessao ativa, cancelamento/reembolso bloqueia).

- Entitlement por e-mail normalizado em acesso_comercial; a conta
  principal/admin (mesma regra do cockpit.conta_principal) e sempre
  liberada, sem depender de compra -- nunca trancar o John fora.
- Webhook Kiwify conforme doc oficial (docs.kiwify.com.br/api-reference/
  webhooks/receiving e subscription-events, lidas 2026-12-30):
  POST JSON, query ?signature= HMAC-SHA1 hex do corpo CRU com o token
  do webhook como chave; idempotencia por order_id+webhook_event_type
  (subscription_id+evento sem pedido); eventos order_approved (paid),
  subscription_renewed, subscription_canceled (periodo pago continua
  ate customer_access.access_until; reembolso has_access=false),
  order_refunded e chargeback (remover acesso pelo evento, pois no
  chargeback customer_access nao e zerado).
- Sem token configurado (KIWIFY_WEBHOOK_TOKEN), webhook recusa: token
  vazio assina com chave vazia e nao prova nada (doc oficial).
- Logs sem e-mail/dado pessoal: so evento e resultado.
"""
import hashlib
import hmac
import logging
from datetime import datetime, timezone

from sqlalchemy import func

from ..config import settings
from ..models import AcessoComercial, User, WebhookEvento

log = logging.getLogger("comercial")


def _sem_tz(valor):
    if isinstance(valor, datetime) and valor.tzinfo:
        return valor.astimezone(timezone.utc).replace(tzinfo=None)
    return valor if isinstance(valor, datetime) else None


def eh_admin(db, user) -> bool:
    """Mesma regra de cockpit.conta_principal (S-415), sem importar o
    cockpit inteiro: ADMIN_EMAILS configurado manda; sem a variavel,
    a primeira conta (menor User.id) e a principal."""
    if user is None or getattr(user, "id", None) is None:
        return False
    bruto = getattr(settings, "admin_emails", "") or ""
    emails = {e.strip().lower()
              for e in bruto.replace(";", ",").replace(" ", ",").split(",")
              if e.strip()}
    if emails:
        email = (getattr(user, "email", "") or "").strip().lower()
        return bool(email and email in emails)
    primeiro = db.query(func.min(User.id)).scalar()
    return primeiro is not None and user.id == primeiro


def acesso_do_email(db, email: str):
    email = (email or "").strip().lower()
    if not email:
        return None
    return db.query(AcessoComercial).filter_by(email=email).first()


def tem_acesso(db, user) -> bool:
    if user is None:
        return False
    if eh_admin(db, user):
        return True
    linha = acesso_do_email(db, getattr(user, "email", ""))
    if linha is None or (linha.status or "") != "ativo":
        return False
    ate = _sem_tz(linha.acesso_ate)
    return ate is None or ate >= datetime.utcnow()


def status_acesso(db, user) -> dict:
    """Para a tela: liberado?, ate quando, link de checkout (env)."""
    checkout = (getattr(settings, "kiwify_checkout_url", "") or "").strip()
    if not checkout.startswith("https://"):
        checkout = ""
    if user is None:
        return {"acesso_liberado": False, "acesso_ate": None,
                "checkout_url": checkout}
    if eh_admin(db, user):
        return {"acesso_liberado": True, "acesso_ate": None,
                "checkout_url": checkout}
    linha = acesso_do_email(db, getattr(user, "email", ""))
    liberado = tem_acesso(db, user)
    ate = _sem_tz(linha.acesso_ate) if linha else None
    return {"acesso_liberado": liberado,
            "acesso_ate": (ate.isoformat() + "Z") if ate else None,
            "checkout_url": checkout}


def assinatura_valida(corpo_cru: bytes, signature: str) -> bool:
    token = (getattr(settings, "kiwify_webhook_token", "") or "").strip()
    if not token or not signature:
        return False
    esperado = hmac.new(token.encode("utf-8"), corpo_cru or b"",
                        hashlib.sha1).hexdigest()
    return hmac.compare_digest(esperado, (signature or "").strip().lower())


def _data_utc(valor):
    """access_until/next_payment da Subscription vem em UTC (ISO)."""
    if not isinstance(valor, str) or not valor.strip():
        return None
    texto = valor.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(texto)
    except ValueError:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
            try:
                dt = datetime.strptime(valor.strip(), fmt)
                break
            except ValueError:
                dt = None
        if dt is None:
            return None
    return _sem_tz(dt)


def _email_do_payload(payload: dict) -> str:
    for chave in ("Customer", "customer"):
        bloco = payload.get(chave)
        if isinstance(bloco, dict):
            email = bloco.get("email") or ""
            if isinstance(email, str) and "@" in email:
                return email.strip().lower()[:254]
    email = payload.get("email") or ""
    return email.strip().lower()[:254] if isinstance(email, str) and "@" in email else ""


def processar_webhook(db, payload: dict) -> dict:
    """Aplica um evento ja autenticado. Idempotente; devolve resumo
    sem dado pessoal. Evento desconhecido/sem e-mail: registra a
    chave e ignora (200 p/ Kiwify nao reenviar em loop)."""
    if not isinstance(payload, dict):
        return {"ok": True, "ignorado": "payload"}
    evento = str(payload.get("webhook_event_type") or "").strip()
    order_id = str(payload.get("order_id") or "").strip()
    sub_id = str(payload.get("subscription_id") or "").strip()
    base = order_id or sub_id
    if evento and base:
        chave = f"kiwify:{base}:{evento}"[:200]
        if db.query(WebhookEvento).filter_by(chave=chave).first():
            log.info("webhook kiwify repetido ignorado evento=%s", evento)
            return {"ok": True, "duplicado": True}
        db.add(WebhookEvento(chave=chave))
    email = _email_do_payload(payload)
    if not evento or not email:
        db.commit()
        log.info("webhook kiwify ignorado evento=%s sem_email=%s",
                 evento or "-", not email)
        return {"ok": True, "ignorado": evento or "sem_evento"}
    sub = payload.get("Subscription") if isinstance(payload.get("Subscription"), dict) else {}
    acesso = sub.get("customer_access") if isinstance(sub.get("customer_access"), dict) else {}
    access_until = _data_utc(acesso.get("access_until")) or _data_utc(sub.get("next_payment"))
    order_status = str(payload.get("order_status") or "").strip().lower()

    linha = acesso_do_email(db, email)
    if linha is None:
        linha = AcessoComercial(email=email)
        db.add(linha)
    if sub_id:
        linha.subscription_id = sub_id[:80]
    if order_id:
        linha.order_id = order_id[:80]
    linha.origem = "kiwify"
    linha.atualizado_em = datetime.utcnow()

    if evento in ("order_approved", "subscription_renewed",
                  "subscription_trial_started", "subscription_plan_changed"):
        # Compra/renovacao aprovada libera. Assinatura: ate o fim do
        # periodo pago (access_until); pagamento unico sem Subscription:
        # sem prazo (o modelo/preco e decisao do John; evento futuro de
        # reembolso/chargeback bloqueia).
        linha.status = "ativo"
        linha.acesso_ate = access_until
    elif evento == "subscription_canceled":
        if order_status == "refunded" or acesso.get("has_access") is False:
            linha.status = "reembolsado"
            linha.acesso_ate = access_until or datetime.utcnow()
        elif access_until and access_until >= datetime.utcnow():
            # Cancelou a renovacao, periodo ja pago continua valendo
            # ate access_until (doc oficial); depois tem_acesso fecha.
            linha.status = "ativo"
            linha.acesso_ate = access_until
        else:
            linha.status = "cancelado"
            linha.acesso_ate = access_until or datetime.utcnow()
    elif evento in ("order_refunded", "subscription_trial_canceled"):
        linha.status = "reembolsado"
        linha.acesso_ate = datetime.utcnow()
    elif evento == "chargeback":
        # Doc oficial: no chargeback customer_access nao e zerado;
        # remover o acesso a partir deste evento.
        linha.status = "chargeback"
        linha.acesso_ate = datetime.utcnow()
    elif evento in ("subscription_late", "order_rejected",
                    "pix_created", "billet_created"):
        # Cobranca recusada/atrasada nao corta periodo ja pago; sem
        # compra aprovada anterior, continua sem acesso.
        if linha.status not in ("ativo",):
            linha.status = "sem_acesso"
    else:
        db.commit()
        log.info("webhook kiwify evento nao tratado evento=%s", evento)
        return {"ok": True, "ignorado": evento}
    db.commit()
    log.info("webhook kiwify aplicado evento=%s status=%s", evento, linha.status)
    return {"ok": True, "evento": evento, "status": linha.status}
