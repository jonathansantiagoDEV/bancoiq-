"""Contas e login do BancoIQ, só com a biblioteca padrão.

- Senha: scrypt com salt aleatório (nunca texto puro, nunca logada).
- Token de sessão: aleatório longo; no banco fica só o SHA-256 dele.
  Logout apaga a sessão (revoga). Validade de 90 dias.
- Limite de tentativas de login em memória (por e-mail + IP): proteção
  básica contra chute de senha. Em mais de uma instância do backend o
  limite vale por instância — suficiente para o uso pessoal atual.
"""
import hashlib
import hmac
import re
import secrets
import time
from datetime import datetime, timedelta

from ..models import AuthSession, User

SESSAO_DIAS = 90
TEMAS = ("claro", "escuro", "automatico")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalizar_email(email: str) -> str:
    return (email or "").strip().lower()


def email_valido(email: str) -> bool:
    return bool(_EMAIL_RE.match(email)) and len(email) <= 254


def hash_senha(senha: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(senha.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)
    return f"scrypt$16384$8$1${salt.hex()}${dk.hex()}"


def conferir_senha(senha: str, guardado: str) -> bool:
    try:
        algo, n, r, p, salt_hex, dk_hex = (guardado or "").split("$")
        if algo != "scrypt":
            return False
        dk = hashlib.scrypt(senha.encode("utf-8"), salt=bytes.fromhex(salt_hex),
                             n=int(n), r=int(r), p=int(p), dklen=len(bytes.fromhex(dk_hex)))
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
    db.add(AuthSession(user_id=user.id, token_hash=_hash_token(token), expires_at=expira))
    db.commit()
    return token, expira


def usuario_do_token(db, token: str) -> User | None:
    if not token:
        return None
    sessao = db.query(AuthSession).filter_by(token_hash=_hash_token(token)).first()
    if not sessao:
        return None
    if sessao.expires_at < datetime.utcnow():
        db.delete(sessao)
        db.commit()
        return None
    return db.query(User).filter_by(id=sessao.user_id).first()


def revogar_token(db, token: str) -> None:
    if not token:
        return
    db.query(AuthSession).filter_by(token_hash=_hash_token(token)).delete(synchronize_session=False)
    db.commit()


# ------------------------------------------------- limite de tentativas
_MAX_FALHAS = 8
_JANELA_SEG = 10 * 60
_falhas: dict[str, list[float]] = {}


def login_bloqueado(chave: str) -> bool:
    agora = time.time()
    recentes = [t for t in _falhas.get(chave, []) if agora - t < _JANELA_SEG]
    _falhas[chave] = recentes
    return len(recentes) >= _MAX_FALHAS


def registrar_falha(chave: str) -> None:
    _falhas.setdefault(chave, []).append(time.time())


def limpar_falhas(chave: str) -> None:
    _falhas.pop(chave, None)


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
from email.message import EmailMessage

from ..config import settings
from ..models import PasswordResetToken

RESET_VALIDADE_MIN = 60
TERMOS_VERSAO = "1.0"
TERMOS_TEXTO = (
    "BancoIQ é uma ferramenta pessoal e gratuita de estudo para concurso. "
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
    (db.query(PasswordResetToken)
     .filter(PasswordResetToken.user_id == user.id,
             PasswordResetToken.used_at.is_(None))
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
    msg["Subject"] = "BancoIQ — redefinir sua senha"
    msg["From"] = settings.smtp_from or settings.smtp_user
    msg["To"] = user.email
    msg.set_content(
        "Você pediu para redefinir a senha do BancoIQ.\n\n"
        f"Abra este link em até {RESET_VALIDADE_MIN} minutos:\n{link}\n\n"
        "Se não foi você, ignore este e-mail: sua senha continua a mesma.\n")
    try:
        if int(settings.smtp_port) == 465:
            servidor = smtplib.SMTP_SSL(settings.smtp_host, 465, timeout=20)
        else:
            servidor = smtplib.SMTP(settings.smtp_host,
                                    int(settings.smtp_port), timeout=20)
            servidor.starttls()
        with servidor:
            if settings.smtp_user:
                servidor.login(settings.smtp_user, settings.smtp_password)
            servidor.send_message(msg)
        return True
    except Exception:
        logging.exception("Falha ao enviar e-mail de recuperação de senha")
        return False


def redefinir_senha(db, token: str, nova_senha: str) -> bool:
    """Consome o token (uso único, dentro da validade) e troca a senha,
    revogando todas as sessões. False genérico para token inválido,
    expirado ou já usado — sem dizer qual foi o caso."""
    if not token or len(nova_senha or "") < 8:
        return False
    linha = (db.query(PasswordResetToken)
             .filter_by(token_hash=_hash_token(token)).first())
    agora = datetime.utcnow()
    if linha is None or linha.used_at is not None or linha.expires_at < agora:
        return False
    user = db.query(User).filter_by(id=linha.user_id).first()
    if user is None:
        return False
    user.password_hash = hash_senha(nova_senha)
    linha.used_at = agora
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
    _pedidos_reset[chave] = recentes
    return len(recentes) >= _MAX_RESET


def registrar_pedido_reset(chave: str) -> None:
    _pedidos_reset.setdefault(chave, []).append(time.time())
