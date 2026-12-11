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
