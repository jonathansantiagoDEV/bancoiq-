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
import math
import unicodedata
from datetime import datetime, timedelta, timezone

from sqlalchemy import String, cast, func, or_
from sqlalchemy.orm import defer

from ..config import settings
from ..models import AcessoComercial, User, WebhookEvento

log = logging.getLogger("comercial")


def _sem_tz(valor):
    if isinstance(valor, datetime) and valor.tzinfo:
        try:
            return valor.astimezone(timezone.utc).replace(tzinfo=None)
        except OverflowError:
            # S-780: aware no extremo do calendario (access_until
            # 9999-12-31T23:00-03:00 ou 0001-01-01T00:30+03:00)
            # estourava a conversao p/ UTC -- 500 no webhook/gate.
            # Vale o limite, padrao S-757 do auth.
            return (datetime.max
                    if (valor.utcoffset() or timedelta(0)) < timedelta(0)
                    else datetime.min)
    if isinstance(valor, datetime):
        return valor
    # S-744: acesso_ate legado em texto/BLOB ("2020-01-01 ...") lia
    # None e tem_acesso tratava como sem prazo (ativo para sempre).
    # Texto parseavel vale a data; resto segue None e quem chama
    # distingue "sem prazo" de "prazo ilegivel".
    if isinstance(valor, (str, bytes)):
        return _data_utc(valor.decode("utf-8", "ignore")
                         if isinstance(valor, bytes) else valor)
    return None


def _texto_legado(valor) -> str:
    # S-744: status/email BLOB legado nao casava com o texto.
    # S-782: NFC tambem -- e-mail "jose\u0301@" decomposto (NFD, comum
    # conforme teclado/sistema) e o mesmo e-mail que o composto
    # (NFC) da compra/conta, mas os bytes diferem e nao casavam.
    if isinstance(valor, bytes):
        valor = valor.decode("utf-8", "ignore")
    if not isinstance(valor, str):
        return ""
    return unicodedata.normalize("NFC", valor.strip().lower())


def eh_admin(db, user) -> bool:
    """Mesma regra de cockpit.conta_principal (S-415), sem importar o
    cockpit inteiro: ADMIN_EMAILS configurado manda; sem a variavel,
    a primeira conta (menor User.id) e a principal."""
    if user is None or getattr(user, "id", None) is None:
        return False
    bruto = getattr(settings, "admin_emails", "") or ""
    emails = {_texto_legado(e)
              for e in bruto.replace(";", ",").replace(" ", ",").split(",")
              if e.strip()}
    if emails:
        email = _texto_legado(getattr(user, "email", ""))
        return bool(email and email in emails)
    primeiro = db.query(func.min(User.id)).scalar()
    return primeiro is not None and user.id == primeiro


def acesso_do_email(db, email: str):
    email = _texto_legado(email)
    if not email:
        return None
    # S-744: CAST p/ e-mail BLOB legado casar com o texto normalizado.
    # S-782: linha legada gravada em NFD tambem casa (a consulta vai
    # em NFC, via _texto_legado). defer: acesso_ate legado ilegivel
    # nao pode estourar no load da linha (prazo via CAST em
    # _prazo_linha).
    coluna = func.lower(cast(AcessoComercial.email, String))
    variantes = {email, unicodedata.normalize("NFD", email)}
    return (db.query(AcessoComercial)
            .options(defer(AcessoComercial.acesso_ate))
            .filter(or_(*[coluna == v for v in variantes]))
            .first())


def _email_provado(db, user) -> bool:
    """S-745: a compra e presa ao e-mail; a conta so herda o acesso
    se provou ser dona do e-mail (Google confirmado ou reset de
    senha). Cadastro por senha nao prova nada: estranho que
    pre-cadastra o e-mail do comprador nao pode ficar com o acesso
    (nem trancar o comprador fora). CAST: flag legada em texto
    ("false") lia True no ORM (padrao S-714)."""
    if getattr(user, "id", None) is None:
        return False
    bruto = (db.query(cast(User.email_verificado, String))
             .filter(User.id == user.id).scalar())
    if isinstance(bruto, bool):
        return bruto
    return _texto_legado(bruto) in ("true", "1", "sim", "t", "yes")


def tem_acesso(db, user) -> bool:
    if user is None:
        return False
    if eh_admin(db, user):
        return True
    if not _email_provado(db, user):
        return False
    linha = acesso_do_email(db, getattr(user, "email", ""))
    if linha is None or _texto_legado(linha.status) != "ativo":
        return False
    bruto, ate = _prazo_linha(db, linha)
    if ate is None:
        # S-744: prazo gravado mas ilegivel nao e "sem prazo".
        return bruto is None
    return ate >= datetime.utcnow()


def _prazo_linha(db, linha):
    """(bruto, datetime|None) lendo acesso_ate via CAST: texto
    legado ilegivel estourava no processor DateTime do ORM (500 no
    gate) e texto vencido precisa valer a data, nao sem-prazo."""
    bruto = (db.query(cast(AcessoComercial.acesso_ate, String))
             .filter(AcessoComercial.id == linha.id).scalar())
    return bruto, _sem_tz(bruto)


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
    ate = _prazo_linha(db, linha)[1] if linha else None
    return {"acesso_liberado": liberado,
            "acesso_ate": (ate.isoformat() + "Z") if ate else None,
            "checkout_url": checkout}


def assinatura_valida(corpo_cru: bytes, signature: str) -> bool:
    token = (getattr(settings, "kiwify_webhook_token", "") or "").strip()
    if not token or not isinstance(signature, str) or not signature:
        return False
    esperado = hmac.new(token.encode("utf-8"), corpo_cru or b"",
                        hashlib.sha1).hexdigest()
    # S-781: signature vem da query (quem chama controla):
    # compare_digest(str, str) levanta TypeError com nao-ASCII e o
    # webhook respondia 500 em vez de recusar. Comparar em bytes.
    return hmac.compare_digest(
        esperado.encode("ascii"),
        signature.strip().lower().encode("utf-8"))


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


def _falso_explicito(valor) -> bool:
    """S-756: has_access falso tambem em texto/numero ("false"/0,
    truthy em Python) -- so `is False` deixava cancelamento com
    reembolso manter o acesso e concessao com has_access falso
    liberar. Ausente/ilegivel nao e falso provado."""
    if valor is False:
        return True
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        return valor == 0
    return _texto_legado(valor) in ("false", "0", "nao", "não", "no", "off")


def _vigente(db, linha) -> bool:
    """Linha com acesso valendo agora (ativo sem prazo ou prazo
    futuro; prazo ilegivel nao e vigente, padrao S-744)."""
    if linha is None or _texto_legado(linha.status) != "ativo":
        return False
    bruto, ate = _prazo_linha(db, linha)
    return bruto is None or (ate is not None and ate >= datetime.utcnow())


def _id_gravado(valor: str) -> str:
    """S-804: id de pedido/assinatura com mais de 80 caracteres
    (largura da coluna) gravado truncado nunca casava com o id
    inteiro do evento seguinte: o reembolso do MESMO pedido caia
    em "outra compra" e o acesso reembolsado continuava liberado.
    Id longo grava como hash (cabe na coluna e distingue ids que
    so diferem depois do caractere 80)."""
    if len(valor) <= 80:
        return valor
    return "sha256:" + hashlib.sha256(valor.encode("utf-8")).hexdigest()


def _mesmo_id(evento: str, gravado) -> bool:
    gravado = _texto_legado(gravado)
    return bool(evento and gravado and (
        evento.lower() == gravado
        or _id_gravado(evento).lower() == gravado))


def _outra_compra(linha, sub_id: str, order_id: str) -> bool:
    """Evento e de outra compra que a gravada na linha? Assinatura
    presente dos dois lados manda; sem ela, pedido (S-743).
    S-840: sem par comparavel mas com id dos dois lados (compra
    unica so com order_id x cancelamento so com subscription_id,
    ou o inverso) tambem e outra compra -- antes caia como
    "mesma" e o cancelamento alheio encurtava/revogava o acesso
    vigente. Linha legada sem id nenhum ou evento sem id nao
    prova ser outra: segue o fluxo de revogar."""
    sub_linha = _texto_legado(linha.subscription_id)
    ped_linha = _texto_legado(linha.order_id)
    if sub_id and sub_linha:
        return not _mesmo_id(sub_id, linha.subscription_id)
    if order_id and ped_linha:
        return not _mesmo_id(order_id, linha.order_id)
    return bool((sub_id or order_id) and (sub_linha or ped_linha))


def _email_do_payload(payload: dict) -> str:
    for chave in ("Customer", "customer"):
        bloco = payload.get(chave)
        if isinstance(bloco, dict):
            email = bloco.get("email") or ""
            if isinstance(email, str) and "@" in email:
                return _texto_legado(email)[:254]
    email = payload.get("email") or ""
    return _texto_legado(email)[:254] if isinstance(email, str) and "@" in email else ""


def processar_webhook(db, payload: dict) -> dict:
    """Aplica um evento ja autenticado. Idempotente; devolve resumo
    sem dado pessoal. Evento desconhecido/sem e-mail: registra a
    chave e ignora (200 p/ Kiwify nao reenviar em loop)."""
    if not isinstance(payload, dict):
        return {"ok": True, "ignorado": "payload"}
    def _id_payload(valor):
        # S-783: id numerico em float integral (123.0) e o mesmo
        # pedido que 123/"123" -- virar "" perdia a idempotencia e
        # o guarda pos-reembolso (replay reliberava). bool (subclasse
        # de int) e NaN/infinito nao sao id: "True"/"nan" colidiriam
        # com ids de verdade na chave.
        if isinstance(valor, bool):
            return ""
        if isinstance(valor, float):
            if not math.isfinite(valor):
                return ""
            valor = int(valor) if valor.is_integer() else valor
        return str(valor).strip() if isinstance(valor, (str, int, float)) else ""
    # S-767: tipo do evento com caixa/espaco (" Order_Approved ")
    # caia em evento nao tratado e quem pagou nao liberava --
    # order_status/e-mail ja normalizavam (padrao S-580/S-605).
    evento = _id_payload(payload.get("webhook_event_type")).lower()
    order_id = _id_payload(payload.get("order_id"))
    sub_id = _id_payload(payload.get("subscription_id"))
    sub = payload.get("Subscription") if isinstance(payload.get("Subscription"), dict) else {}
    acesso = sub.get("customer_access") if isinstance(sub.get("customer_access"), dict) else {}
    access_until = _data_utc(acesso.get("access_until")) or _data_utc(sub.get("next_payment"))
    base = order_id or sub_id
    if evento and base:
        # S-742: subscription_id+evento colidia entre renovacoes --
        # a 2a renovacao (sem order_id) era "duplicado" e o prazo
        # nao andava. O fim do periodo pago separa renovacao nova
        # de replay exato (mesmo access_until = mesmo evento).
        chave = f"kiwify:{base}:{evento}"
        if access_until is not None:
            chave += f":{access_until.isoformat()}"
        if len(chave) > 200:
            # S-804: truncar a chave colidia eventos distintos do
            # mesmo id longo (aprovado x reembolsado viravam um so);
            # hash da chave inteira mantem replay = duplicado e
            # evento diferente = evento diferente.
            chave = "kiwify:sha256:" + hashlib.sha256(
                chave.encode("utf-8")).hexdigest()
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
    order_status = _id_payload(payload.get("order_status")).lower()

    linha = acesso_do_email(db, email)
    _concessao = evento in ("order_approved", "subscription_renewed",
                            "subscription_trial_started",
                            "subscription_plan_changed")
    # S-754: evento de assinatura (ou com customer_access) sem
    # access_until/next_payment parseavel nao prova prazo -- tratar
    # como pagamento unico sem prazo virava vitalicio. Pagamento
    # unico e so order_approved sem customer_access (S-737).
    _assinatura = evento in ("subscription_renewed",
                             "subscription_trial_started",
                             "subscription_plan_changed") \
        or isinstance(sub.get("customer_access"), dict)
    # S-867: order_status terminal no snapshot de um evento de
    # concessao (aprovado reenviado apos o reembolso/chargeback)
    # vale como has_access falso nas guardas e na concessao --
    # so o subscription_canceled olhava order_status e o
    # aprovado reembolsado liberava sem prazo.
    _has_access_falso = ("has_access" in acesso
                         and _falso_explicito(acesso.get("has_access"))) \
        or order_status in ("refunded", "chargeback")
    if linha is not None and not _concessao:
        # S-743: evento que nao concede (reembolso/chargeback/
        # cancelamento/atraso/pix de OUTRA compra) nao revoga nem
        # sobrescreve os ids da compra vigente gravada na linha.
        # Assinatura presente dos dois lados manda; sem ela, pedido.
        _outra = _outra_compra(linha, sub_id, order_id)  # S-840
        if _outra:
            db.commit()
            log.info("webhook kiwify de outra compra ignorado evento=%s",
                     evento)
            return {"ok": True, "ignorado": "outra_compra"}
    if (linha is not None and evento == "order_approved" and order_id
            and _mesmo_id(order_id, linha.order_id)  # S-804
            and _texto_legado(linha.status) in ("reembolsado", "chargeback")):
        # S-743: aprovado fora de ordem do MESMO pedido ja
        # reembolsado/chargeback nao relibera (replay pos-reembolso).
        db.commit()
        log.info("webhook kiwify aprovado pos-reembolso ignorado")
        return {"ok": True, "ignorado": "pos_reembolso"}
    if linha is not None and _texto_legado(linha.status) in (
            "reembolsado", "chargeback") and (
            not _concessao or _has_access_falso
            or (_assinatura and access_until is None)
            or (access_until is not None
                and access_until < datetime.utcnow())):
        # S-816: estado terminal (reembolso/chargeback) so sai com
        # concessao nova de verdade. Evento fora de ordem gerado
        # antes do reembolso -- cancelamento com access_until
        # futuro reliberava direto, pix/renovacao sem prazo
        # apagavam o terminal p/ "sem_acesso" e o replay do
        # aprovado escapava do guarda S-743 -- nao sobrescreve
        # status nem ids da compra reembolsada.
        db.commit()
        log.info("webhook kiwify pos-reembolso ignorado evento=%s", evento)
        return {"ok": True, "ignorado": "pos_reembolso"}
    if _concessao and _vigente(db, linha):
        # S-755: concessao ja vencida (aprovado/renovacao antiga fora
        # de ordem) ou de assinatura sem prazo provado (S-754) nao
        # derruba acesso vigente nem troca os ids da compra atual;
        # revogar e papel de reembolso/chargeback/cancelamento.
        # S-756: has_access falso de OUTRA compra idem (o da propria
        # compra vigente segue e revoga abaixo).
        _outra = _outra_compra(linha, sub_id, order_id)  # S-840
        # S-766: concessao futura mas MAIS CURTA que o prazo vigente
        # (renovacao anterior fora de ordem, ou assinatura sobre
        # pagamento unico sem prazo) tambem nao encurta o periodo
        # ja pago -- S-755 so cobria a ja vencida. has_access falso
        # da propria compra segue revogando abaixo (S-756).
        _bruto_vigente, _ate_vigente = _prazo_linha(db, linha)
        _mais_curta = (not _has_access_falso
                       and access_until is not None
                       and (_bruto_vigente is None
                            or (_ate_vigente is not None
                                and access_until < _ate_vigente)))
        if ((access_until is not None and access_until < datetime.utcnow())
                or (_assinatura and access_until is None)
                or (_has_access_falso and _outra)
                or _mais_curta):
            db.commit()
            log.info("webhook kiwify concessao vencida ignorada evento=%s",
                     evento)
            return {"ok": True, "ignorado": "concessao_vencida"}
    if linha is None:
        linha = AcessoComercial(email=email)
        db.add(linha)
    # S-853: evento que nao concede (pix/billet de renovacao,
    # atraso, recusa, cancelamento, desconhecido) nao troca id ja
    # gravado da compra vigente -- o pix novo sobrescrevia o
    # order_id e o reembolso do pedido que pagou caia em "outra
    # compra" (S-743), mantendo acesso reembolsado. Id vazio
    # preenche (linha legada/nova); concessao troca (compra nova,
    # guardas acima ja filtraram a vencida/mais curta).
    if sub_id and (_concessao
                   or not _texto_legado(linha.subscription_id)):
        linha.subscription_id = _id_gravado(sub_id)  # S-804
    if order_id and (_concessao
                     or not _texto_legado(linha.order_id)):
        linha.order_id = _id_gravado(order_id)  # S-804
    linha.origem = "kiwify"
    linha.atualizado_em = datetime.utcnow()

    if evento in ("order_approved", "subscription_renewed",
                  "subscription_trial_started", "subscription_plan_changed"):
        # Compra/renovacao aprovada libera. Assinatura: ate o fim do
        # periodo pago (access_until); pagamento unico sem Subscription:
        # sem prazo (o modelo/preco e decisao do John; evento futuro de
        # reembolso/chargeback bloqueia).
        if _has_access_falso:
            # S-756: customer_access diz sem acesso (ex.: aprovado
            # fora de ordem pos-reembolso) -- nao concede.
            # S-867: idem order_status terminal no snapshot.
            linha.status = ("chargeback" if order_status == "chargeback"
                            else "reembolsado")
            linha.acesso_ate = datetime.utcnow()
        elif _assinatura and access_until is None:
            # S-754: assinatura sem prazo provado nao e vitalicio;
            # evento valido posterior (renovacao com access_until)
            # libera. Sem acesso ate la.
            linha.status = "sem_acesso"
            linha.acesso_ate = datetime.utcnow()
        else:
            linha.status = "ativo"
            linha.acesso_ate = access_until
    elif evento == "subscription_canceled":
        if order_status in ("refunded", "chargeback") \
                or _has_access_falso:
            linha.status = ("chargeback" if order_status == "chargeback"
                            else "reembolsado")
            linha.acesso_ate = access_until or datetime.utcnow()
        elif access_until is None and _vigente(db, linha):
            # S-864: cancelamento sem access_until nao prova o fim
            # do periodo pago -- nao corta acesso vigente gravado
            # (sem prazo ou prazo futuro); o prazo gravado segue.
            linha.status = "ativo"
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
        if _texto_legado(linha.status) != "ativo":
            linha.status = "sem_acesso"
    else:
        db.commit()
        log.info("webhook kiwify evento nao tratado evento=%s", evento)
        return {"ok": True, "ignorado": evento}
    db.commit()
    log.info("webhook kiwify aplicado evento=%s status=%s", evento, linha.status)
    return {"ok": True, "evento": evento, "status": linha.status}
