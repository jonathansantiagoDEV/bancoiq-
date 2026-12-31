"""Contas e login do Editalize, só com a biblioteca padrão.

- Senha: scrypt com salt aleatório (nunca texto puro, nunca logada).
- Token de sessão: aleatório longo; no banco fica só o SHA-256 dele.
  Logout apaga a sessão (revoga). Validade de 90 dias.
- Limite de tentativas de login em memória (conta, conta+IP e IP — P1.6):
  proteção básica contra chute de senha sem trancar o dono pelo ataque
  de outro. Em mais de uma instância do backend o limite vale por
  instância — suficiente para o uso pessoal atual.
"""
import hashlib
import hmac
import re
import secrets
import threading
import time
import unicodedata
from datetime import datetime, timedelta, timezone

from sqlalchemy import String, cast, or_
from sqlalchemy.orm import defer

from ..models import AuthSession, User

SESSAO_DIAS = 90
# S-101: teto da senha antes do scrypt. Sem teto, corpo de ate 2 MB
# virava senha de ~1 milhao de caracteres amplificando CPU/memoria
# por chamada (cadastro nem freio tinha). 1024 e folga larga p/
# gerenciador de senha e nao tranca conta existente legitima.
SENHA_MAX = 1024
TEMAS = ("claro", "escuro", "automatico")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalizar_email(email: str) -> str:
    # S-782: NFC -- o mesmo e-mail acentuado pode chegar composto
    # (NFC) ou decomposto (NFD) conforme teclado/sistema; sem
    # unificar, cadastro e compra viram e-mails diferentes.
    return unicodedata.normalize("NFC", (email or "").strip().lower())


def email_valido(email: str) -> bool:
    return bool(_EMAIL_RE.match(email)) and len(email) <= 254


def hash_senha(senha: str) -> str:
    if len(senha or "") > SENHA_MAX:
        raise ValueError("senha longa demais")
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(senha.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)
    return f"scrypt$16384$8$1${salt.hex()}${dk.hex()}"


def conferir_senha(senha: str, guardado: str) -> bool:
    if len(senha or "") > SENHA_MAX:
        return False  # S-101: gigante nem chega ao scrypt
    try:
        # S-769: hash legado em BLOB (coluna antiga sem tipo forte,
        # padrao S-744) nunca conferia -- split("$") em bytes caia
        # no except e o dono ficava fora mesmo com a senha certa.
        if isinstance(guardado, bytes):
            guardado = guardado.decode("utf-8")
        algo, n, r, p, salt_hex, dk_hex = (guardado or "").split("$")
        if algo != "scrypt":
            return False
        n, r, p = int(n), int(r), int(p)
        salt, esperado = bytes.fromhex(salt_hex), bytes.fromhex(dk_hex)
        # S-656: parametro legado/corrompido fora de faixa sa nao
        # chega ao scrypt -- p=1000 gastava ~1min de CPU por login
        # (o n gigante o OpenSSL recusa, p/r nao). Hash atual e
        # 16384/8/1, salt 16, dk 32; folga larga, trabalho total
        # limitado a 4x o atual.
        if not (1024 <= n <= 131072 and n & (n - 1) == 0
                and 1 <= r <= 16 and 1 <= p <= 4
                and n * r * p <= 524288
                and 8 <= len(salt) <= 64
                and 16 <= len(esperado) <= 64):
            return False
        dk = hashlib.scrypt(senha.encode("utf-8"), salt=salt,
                             n=n, r=r, p=p, dklen=len(esperado))
        return hmac.compare_digest(dk.hex(), dk_hex)
    except Exception:
        return False


# Hash descartável para gastar o mesmo tempo quando o e-mail não existe
# (não revelar, pelo tempo de resposta, se a conta existe).
_HASH_FALSO = hash_senha(secrets.token_urlsafe(24))


def conferir_ou_queimar(senha: str, user: User | None) -> bool:
    if user is None:
        conferir_senha(senha, _HASH_FALSO)
        return False
    return conferir_senha(senha, user.password_hash)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def criar_sessao(db, user: User) -> tuple[str, datetime]:
    token = secrets.token_urlsafe(48)
    expira = datetime.utcnow() + timedelta(days=SESSAO_DIAS)
    # S-037: purga oportunista das sessoes ja vencidas (invalidas; sem
    # isto, token que nunca volta deixava a linha para sempre)
    (db.query(AuthSession)
     .filter(AuthSession.expires_at < datetime.utcnow())
     .delete(synchronize_session=False))
    # S-737 (ordem John 2026-12-30): 1 sessao ativa por conta -- login
    # novo derruba as sessoes anteriores da mesma conta, para a conta
    # comprada nao ser usada por duas pessoas ao mesmo tempo. A sessao
    # derrubada recebe 401 com aviso claro (ver _exigir_login/aluno_id).
    (db.query(AuthSession)
     .filter(AuthSession.user_id == user.id)
     .delete(synchronize_session=False))
    db.add(AuthSession(user_id=user.id, token_hash=_hash_token(token), expires_at=expira))
    db.commit()
    return token, expira


def _sem_tz(valor: datetime | None) -> datetime | None:
    # S-431: Postgres timestamptz volta aware; o relogio interno e
    # naive UTC (classe S-387/S-428).
    if valor is not None and valor.tzinfo:
        try:
            return valor.astimezone(timezone.utc).replace(tzinfo=None)
        except OverflowError:
            # S-757: aware no extremo do calendario estoura a
            # conversao p/ UTC; vale o limite, nunca 500 no gate
            # (padrao S-628 dos agents).
            return (datetime.max if valor.utcoffset() < timedelta(0)
                    else datetime.min)
    return valor


def _data_legada(valor) -> datetime | None:
    """S-757: expires_at legado em texto/BLOB. Texto parseavel vale
    a data; resto vale None (sem validade provavel = vencida)."""
    if isinstance(valor, datetime):
        return _sem_tz(valor)
    if isinstance(valor, bytes):
        valor = valor.decode("utf-8", "ignore")
    if not isinstance(valor, str) or not valor.strip():
        return None
    texto = valor.strip().replace("Z", "+00:00")
    try:
        return _sem_tz(datetime.fromisoformat(texto))
    except ValueError:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
            try:
                return datetime.strptime(valor.strip(), fmt)
            except ValueError:
                continue
    return None


def usuario_do_token(db, token: str) -> User | None:
    if not isinstance(token, str) or not token:
        return None
    # S-757: expires_at via CAST -- texto ilegivel/BLOB legado
    # estourava no processor DateTime do ORM ao carregar a sessao
    # (500 em toda rota autenticada, gate incluso, ate p/ admin).
    # S-795: token_hash legado em BLOB nao casava com o texto do
    # hash (padrao S-744/S-769) e a sessao valida recebia 401;
    # pelo CAST, o hash legivel gravado vale igual ao texto.
    linha = (db.query(AuthSession.id, AuthSession.user_id,
                      cast(AuthSession.expires_at, String))
             .filter(cast(AuthSession.token_hash, String)
                     == _hash_token(token)).first())
    if not linha:
        return None
    # S-431: expires_at NULL/ilegivel legado = sem validade
    # provavel, trata como vencida (nunca sessao eterna)
    expira = _data_legada(linha[2])
    if expira is None or expira < datetime.utcnow():
        (db.query(AuthSession).filter_by(id=linha[0])
         .delete(synchronize_session=False))
        db.commit()
        return None
    # S-817: datas legadas do usuario fora do load -- created_at/
    # termos_aceitos_em ilegiveis estouravam no processor
    # DateTime e a sessao valida (dono/admin incluso) virava 500
    # em toda rota autenticada (padrao S-757/S-805).
    return (db.query(User)
            .options(defer(User.created_at),
                     defer(User.termos_aceitos_em))
            .filter_by(id=linha[1]).first())


def revogar_token(db, token: str) -> None:
    if not token:
        return
    # S-795: idem usuario_do_token -- BLOB legado revoga tambem.
    (db.query(AuthSession)
     .filter(cast(AuthSession.token_hash, String) == _hash_token(token))
     .delete(synchronize_session=False))
    db.commit()


# ------------------------------------------------- limite de tentativas
# P1.6: três camadas na mesma janela de 10 min, em memória do processo
# (reiniciar zera a janela, mesmo padrão do teto de uso do P0.2).
# Antes era só e-mail|IP com o IP do proxy do Render — igual para todo
# mundo — e 8 erros de um atacante trancavam o dono junto.
# - conta+IP 8: quem erra repetido da mesma origem pausa; o dono, de
#   outro IP e com a senha certa, entra normal.
# - conta 30: força bruta distribuída (muitos IPs) desacelera para no
#   máximo 30 chutes/10min na conta. O preço: sob ataque sustentado o
#   dono também espera a janela deslizar (até 10 min, nunca tranca
#   indefinida — tentativa bloqueada não renova a janela). Login pelo
#   Google já vinculado não passa por aqui e segue como saída.
# - IP 30: um IP chutando muitas contas (spraying) pausa, sem bloquear
#   quem vem de outro IP.
_MAX_FALHAS_PAR = 8
_MAX_FALHAS_CONTA = 30
_MAX_FALHAS_IP = 30
_JANELA_SEG = 10 * 60
_falhas: dict[str, list[float]] = {}
# S-034: teto de CHAVES dos contadores em memória. A chave leva e-mail
# controlado por quem chama, sem login: e-mail aleatório em loop
# deixava uma entrada por e-mail guardada para sempre (a janela só é
# conferida ao reler a mesma chave) — memória crescendo sem limite.
_FALHAS_MAX_CHAVES = 10000
_RESET_MAX_CHAVES = 10000


def _limitar_chaves(contador: dict, janela: float, maximo: int,
                    teto_da_chave) -> None:
    """Mantém o contador com no máximo `maximo` chaves: primeiro purga
    as vencidas/vazias; se ainda passar, sai a mais antiga que NÃO
    está bloqueando ninguém (bloqueio vigente é preservado; só sai
    bloqueante se não houver outra). Evacua em lote até 90% do teto
    para não varrer o dict a cada inserção sob enxurrada."""
    if len(contador) <= maximo:
        return
    agora = time.time()
    for chave in list(contador):
        recentes = [t for t in contador[chave] if agora - t < janela]
        if recentes:
            contador[chave] = recentes
        else:
            del contador[chave]
    if len(contador) <= maximo:
        return
    alvo = int(maximo * 0.9)
    ordenadas = sorted(
        contador,
        key=lambda c: (len(contador[c]) >= teto_da_chave(c),
                       contador[c][-1] if contador[c] else 0.0))
    for chave in ordenadas[:len(contador) - alvo]:
        del contador[chave]


def _chaves(email: str, ip: str) -> tuple[tuple[str, int], ...]:
    return ((f"par:{email}|{ip}", _MAX_FALHAS_PAR),
            (f"conta:{email}", _MAX_FALHAS_CONTA),
            (f"ip:{ip}", _MAX_FALHAS_IP))


def login_bloqueado(email: str, ip: str) -> bool:
    agora = time.time()
    bloqueado = False
    for chave, teto in _chaves(email, ip):
        recentes = [t for t in _falhas.get(chave, []) if agora - t < _JANELA_SEG]
        if recentes:
            _falhas[chave] = recentes
        else:
            _falhas.pop(chave, None)
        bloqueado = bloqueado or len(recentes) >= teto
    return bloqueado


def _teto_falha(chave: str) -> int:
    if chave.startswith("par:"):
        return _MAX_FALHAS_PAR
    if chave.startswith("ip:"):
        return _MAX_FALHAS_IP
    return _MAX_FALHAS_CONTA


def registrar_falha(email: str, ip: str) -> None:
    agora = time.time()
    for chave, _teto in _chaves(email, ip):
        recentes = [t for t in _falhas.get(chave, [])
                    if agora - t < _JANELA_SEG]
        recentes.append(agora)
        _falhas[chave] = recentes
    _limitar_chaves(_falhas, _JANELA_SEG, _FALHAS_MAX_CHAVES, _teto_falha)


def limpar_falhas(email: str, ip: str) -> None:
    # Acerto zera conta e par; o contador do IP fica (é evidência de
    # spraying daquela origem, não do dono).
    _falhas.pop(f"conta:{email}", None)
    _falhas.pop(f"par:{email}|{ip}", None)


# ------------------------------------------- recuperação de senha + termos
# Fluxo honesto, sem vazar existência de conta:
# - POST /auth/recuperar-senha responde SEMPRE a mesma mensagem genérica,
#   exista ou não o e-mail, e nunca devolve o token na resposta.
# - O token (aleatório longo) só viaja por e-mail; no banco fica o
#   SHA-256, validade de 1 hora, uso único, e pedir outro invalida os
#   anteriores. Redefinir revoga todas as sessões da conta.
# - Sem SMTP configurado no servidor (SMTP_HOST etc.), nenhum e-mail sai
#   e a resposta diz isso (campo "entrega": "indisponivel", igual para
#   qualquer e-mail) em vez de fingir que enviou.
import logging
import smtplib
import ssl
from email.message import EmailMessage

from ..config import settings
from ..models import PasswordResetToken

RESET_VALIDADE_MIN = 60
TERMOS_VERSAO = "1.0"
TERMOS_TEXTO = (
    "Editalize é uma ferramenta pessoal e gratuita de estudo para concurso. "
    "As questões oficiais pertencem às respectivas bancas e órgãos; as "
    "inéditas são material de treino sem garantia de cair na prova. "
    "Seu progresso, anotações e arquivos importados são seus e ficam "
    "vinculados à sua conta. Não compartilhe sua senha. O serviço é "
    "oferecido como está, sem garantia de disponibilidade ou de aprovação."
)


def email_configurado() -> bool:
    return bool((settings.smtp_host or "").strip()
                and (settings.smtp_from or settings.smtp_user or "").strip())


def criar_token_reset(db, user: User) -> str:
    """Invalida tokens anteriores e cria um novo. Devolve o token puro
    (só para montar o e-mail — nunca vai para resposta HTTP nem log)."""
    agora = datetime.utcnow()
    # S-037: purga oportunista dos tokens mortos (usados ou vencidos,
    # ja invalidos) antes de invalidar os vigentes desta conta
    (db.query(PasswordResetToken)
     .filter(or_(PasswordResetToken.used_at.isnot(None),
                 PasswordResetToken.expires_at < agora))
     .delete(synchronize_session=False))
    (db.query(PasswordResetToken)
     .filter(PasswordResetToken.user_id == user.id,
             # S-805: used_at vazio legado tambem e nao usado --
             # pedir outro link invalida o anterior igual.
             or_(PasswordResetToken.used_at.is_(None),
                 cast(PasswordResetToken.used_at, String) == ""))
     .update({PasswordResetToken.used_at: agora}, synchronize_session=False))
    token = secrets.token_urlsafe(48)
    db.add(PasswordResetToken(
        user_id=user.id, token_hash=_hash_token(token),
        expires_at=agora + timedelta(minutes=RESET_VALIDADE_MIN)))
    db.commit()
    return token


def enviar_email_reset(user: User, token: str) -> bool:
    """Envia o link de redefinição via SMTP configurado. False se o
    envio não está configurado ou falhou (sem detalhe para o cliente)."""
    if not email_configurado():
        return False
    base = (settings.app_url or "").rstrip("/")
    link = f"{base}/?redefinir={token}"
    msg = EmailMessage()
    msg["Subject"] = "Editalize — redefinir sua senha"
    msg["From"] = settings.smtp_from or settings.smtp_user
    msg["To"] = user if isinstance(user, str) else user.email
    msg.set_content(
        "Você pediu para redefinir a senha do Editalize.\n\n"
        f"Abra este link em até {RESET_VALIDADE_MIN} minutos:\n{link}\n\n"
        "Se não foi você, ignore este e-mail: sua senha continua a mesma.\n")
    try:
        # S-100: contexto padrao verifica certificado e hostname.
        # Sem ele, starttls()/SMTP_SSL aceitavam qualquer certificado
        # (MITM capturava credencial SMTP e o link de reset).
        contexto = ssl.create_default_context()
        if int(settings.smtp_port) == 465:
            servidor = smtplib.SMTP_SSL(settings.smtp_host, 465, timeout=20,
                                        context=contexto)
        else:
            servidor = smtplib.SMTP(settings.smtp_host,
                                    int(settings.smtp_port), timeout=20)
            servidor.starttls(context=contexto)
        with servidor:
            if settings.smtp_user:
                servidor.login(settings.smtp_user, settings.smtp_password)
            servidor.send_message(msg)
        return True
    except Exception:
        logging.exception("Falha ao enviar e-mail de recuperação de senha")
        return False


def enviar_email_reset_async(user, token: str) -> None:
    """S-117 (M2): envia em segundo plano. Esperar o SMTP na
    resposta revelava pelo tempo se o e-mail tem conta (sem conta
    respondia na hora; com conta, ate o timeout de 20s), apesar da
    mensagem generica. Captura so o e-mail (str) p/ nao prender a
    sessao do banco na thread."""
    destino = user if isinstance(user, str) else user.email
    threading.Thread(target=enviar_email_reset, args=(destino, token),
                     daemon=True).start()


def redefinir_senha(db, token: str, nova_senha: str) -> bool:
    """Consome o token (uso único, dentro da validade) e troca a senha,
    revogando todas as sessões. False genérico para token inválido,
    expirado ou já usado — sem dizer qual foi o caso."""
    # Senha inválida recusa antes de tocar no token: não consome.
    if not isinstance(token, str) or not token \
            or not isinstance(nova_senha, str) \
            or not 8 <= len(nova_senha) <= SENHA_MAX:
        return False
    agora = datetime.utcnow()
    token_hash = _hash_token(token)
    # S-805: token_hash/expires_at/used_at legados pelo CAST --
    # hash em BLOB nao casava com o texto e o dono com o link
    # certo ficava fora; expires_at ilegivel/vencido em BLOB
    # passava no >= do SQL (texto/blob ordenam acima da data) e
    # o load da linha estourava no processor DateTime (500).
    # Validade so com data parseavel e nao vencida (padrao
    # S-757); used_at vazio legado conta nao usado.
    candidatas = (db.query(PasswordResetToken.id,
                           PasswordResetToken.user_id,
                           cast(PasswordResetToken.expires_at, String),
                           cast(PasswordResetToken.used_at, String))
                  .filter(cast(PasswordResetToken.token_hash, String)
                          == token_hash).all())
    linha = None
    for cand_id, cand_user, expira_bruto, usado_bruto in candidatas:
        if usado_bruto is not None and str(usado_bruto).strip():
            continue
        expira = _data_legada(expira_bruto)
        if expira is not None and expira >= agora:
            linha = (cand_id, cand_user)
            break
    if linha is None:
        db.rollback()
        return False
    # S-308: reivindica o token num UPDATE atômico ANTES de trocar a
    # senha. Antes era check-then-act (lia used_at NULL, rodava o
    # scrypt lento e só marcava used_at no commit): duas chamadas
    # simultâneas com o mesmo token passavam as duas e as duas
    # trocavam a senha. Agora quem perde a corrida espera o commit da
    # vencedora, reavalia o WHERE e recebe rowcount 0. A fronteira de
    # validade é a mesma de antes (expirado é expires_at < agora). A
    # reivindicação vai na mesma transação da troca: se algo falhar
    # depois, o rollback devolve o token.
    reivindicados = (db.query(PasswordResetToken)
                     .filter(PasswordResetToken.id == linha[0],
                             or_(PasswordResetToken.used_at.is_(None),
                                 cast(PasswordResetToken.used_at, String)
                                 == ""))
                     .update({PasswordResetToken.used_at: agora},
                             synchronize_session=False))
    if reivindicados != 1:
        db.rollback()
        return False
    # S-817: idem usuario_do_token -- data legada ilegivel do
    # usuario nao pode derrubar o reset com link certo.
    user = (db.query(User)
            .options(defer(User.created_at),
                     defer(User.termos_aceitos_em))
            .filter_by(id=linha[1]).first())
    if user is None:
        db.rollback()  # conta sumiu: não consome o token
        return False
    user.password_hash = hash_senha(nova_senha)
    user.senha_definida = True  # S-261: agora conhece a senha
    # S-745: o link chegou na caixa do e-mail -- dono provado, igual
    # ao Google confirmado (libera o entitlement preso ao e-mail).
    user.email_verificado = True
    (db.query(AuthSession).filter_by(user_id=user.id)
     .delete(synchronize_session=False))
    db.commit()
    return True


# Limite de pedidos de recuperação (por e-mail+IP), mesmo espírito do login.
_MAX_RESET = 5
_pedidos_reset: dict[str, list[float]] = {}


def reset_bloqueado(chave: str) -> bool:
    agora = time.time()
    recentes = [t for t in _pedidos_reset.get(chave, [])
                if agora - t < 3600]
    if recentes:
        _pedidos_reset[chave] = recentes
    else:
        # S-034: consultar chave nova não deixa entrada vazia guardada
        _pedidos_reset.pop(chave, None)
    return len(recentes) >= _MAX_RESET


def registrar_pedido_reset(chave: str) -> None:
    agora = time.time()
    recentes = [t for t in _pedidos_reset.get(chave, [])
                if agora - t < 3600]
    recentes.append(agora)
    _pedidos_reset[chave] = recentes
    _limitar_chaves(_pedidos_reset, 3600, _RESET_MAX_CHAVES,
                    lambda _chave: _MAX_RESET)
