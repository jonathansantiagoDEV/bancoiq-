"""S-308 (grave): token de reset nao era uso unico sob concorrencia.

redefinir_senha fazia check-then-act: lia o token (used_at NULL),
rodava o scrypt lento e so depois marcava used_at no commit. Duas
chamadas simultaneas com o mesmo token passavam as duas na leitura e
as duas trocavam a senha (a ultima a commitar vencia, sem erro).

Correcao: reivindicar o token com um UPDATE atomico (used_at IS NULL
e dentro da validade) exigindo rowcount == 1 antes de trocar a senha,
na mesma transacao. Senha invalida continua recusada ANTES de tocar
no token (nao consome), como ja era.

O teste de concorrencia e deterministico: hash_senha e substituido
por uma barreira de 2 participantes. Antes da correcao, as duas
threads so chegam ao hash depois de passar na leitura do token, a
barreira libera as duas juntas e as duas retornam True. Depois da
correcao, so a vencedora chega ao hash (a perdedora fica no UPDATE
atomico e recebe rowcount 0), a barreira estoura o timeout curto e
exatamente uma retorna True, com a senha final sendo a da vencedora.

Banco proprio em WAL com busy timeout largo: e o comportamento de
escritores concorrentes do Postgres de producao (segundo UPDATE
espera o commit do primeiro e reavalia o WHERE), sem SQLITE_BUSY
espurio do journal padrao.
"""
import hashlib
import os
import sys
import tempfile
import threading
import uuid
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s308-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, event  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.database import Base  # noqa: E402
from app.models import AuthSession, PasswordResetToken, User  # noqa: E402
from app.services import auth  # noqa: E402

_engine = create_engine(
    f"sqlite:///{_tmp}/s308.db",
    connect_args={"check_same_thread": False, "timeout": 30})


@event.listens_for(_engine, "connect")
def _wal(dbapi_conn, _rec):
    dbapi_conn.execute("PRAGMA journal_mode=WAL")


Base.metadata.create_all(bind=_engine, tables=[
    User.__table__, PasswordResetToken.__table__, AuthSession.__table__])
_Sessao = sessionmaker(bind=_engine, autoflush=False, autocommit=False)


def _conta_com_token(expira_em_min=60):
    """Cria conta + token de reset conhecido. Devolve (email, token)."""
    email = f"s308-{uuid.uuid4().hex[:10]}@exemplo.com"
    token = f"token-s308-{uuid.uuid4().hex}"
    db = _Sessao()
    try:
        user = User(email=email, name="Teste",
                    password_hash=auth.hash_senha("senha-antiga-1"))
        db.add(user)
        db.flush()
        db.add(PasswordResetToken(
            user_id=user.id,
            token_hash=hashlib.sha256(token.encode()).hexdigest(),
            expires_at=datetime.utcnow() + timedelta(minutes=expira_em_min)))
        db.commit()
    finally:
        db.close()
    return email, token


def _senha_confere(email, senha):
    db = _Sessao()
    try:
        user = db.query(User).filter_by(email=email).first()
        return auth.conferir_senha(senha, user.password_hash)
    finally:
        db.close()


def test_concorrencia_mesmo_token_so_um_vence():
    email, token = _conta_com_token()
    senhas = {"a": "senha-vencedora-a", "b": "senha-vencedora-b"}
    barreira = threading.Barrier(2)
    hash_real = auth.hash_senha

    def hash_com_barreira(senha):
        try:
            barreira.wait(timeout=1.5)
        except threading.BrokenBarrierError:
            pass  # depois da correcao so a vencedora chega aqui
        return hash_real(senha)

    resultados = {}

    def tentar(nome):
        db = _Sessao()
        try:
            resultados[nome] = auth.redefinir_senha(db, token, senhas[nome])
        finally:
            db.close()

    auth.hash_senha = hash_com_barreira
    try:
        threads = [threading.Thread(target=tentar, args=(nome,))
                   for nome in senhas]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=30)
    finally:
        auth.hash_senha = hash_real

    assert sorted(resultados.values()) == [False, True], resultados
    vencedor = next(n for n, ok in resultados.items() if ok)
    perdedor = next(n for n, ok in resultados.items() if not ok)
    assert _senha_confere(email, senhas[vencedor])
    assert not _senha_confere(email, senhas[perdedor])
    print("test_concorrencia_mesmo_token_so_um_vence OK")


def test_segundo_uso_sequencial_falha():
    email, token = _conta_com_token()
    db = _Sessao()
    try:
        assert auth.redefinir_senha(db, token, "primeira-senha-1") is True
        assert auth.redefinir_senha(db, token, "segunda-senha-2") is False
    finally:
        db.close()
    assert _senha_confere(email, "primeira-senha-1")
    assert not _senha_confere(email, "segunda-senha-2")
    print("test_segundo_uso_sequencial_falha OK")


def test_senha_invalida_nao_consome_token():
    email, token = _conta_com_token()
    db = _Sessao()
    try:
        assert auth.redefinir_senha(db, token, "curta") is False
        assert auth.redefinir_senha(db, token, "x" * (auth.SENHA_MAX + 1)) is False
        # token segue vivo: o uso valido depois funciona
        assert auth.redefinir_senha(db, token, "senha-valida-1") is True
    finally:
        db.close()
    assert _senha_confere(email, "senha-valida-1")
    print("test_senha_invalida_nao_consome_token OK")


def test_token_invalido_e_expirado_falham_sem_trocar():
    email, token = _conta_com_token(expira_em_min=-1)
    db = _Sessao()
    try:
        assert auth.redefinir_senha(db, "token-inventado", "senha-nova-1") is False
        assert auth.redefinir_senha(db, token, "senha-nova-1") is False
        assert auth.redefinir_senha(db, "", "senha-nova-1") is False
    finally:
        db.close()
    assert _senha_confere(email, "senha-antiga-1")
    print("test_token_invalido_e_expirado_falham_sem_trocar OK")


if __name__ == "__main__":
    test_concorrencia_mesmo_token_so_um_vence()
    test_segundo_uso_sequencial_falha()
    test_senha_invalida_nao_consome_token()
    test_token_invalido_e_expirado_falham_sem_trocar()
    print("S-308 OK")
