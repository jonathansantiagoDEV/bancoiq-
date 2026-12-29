"""S-460: datetime aware (Postgres timestamptz) saia com sufixo Z
colado no offset: "2026-12-29T12:00:00+00:00Z" (ISO invalido).

_usuario_out (criado_em) e _destaque_out (atualizado_em) faziam
.isoformat() + "Z" sem o _sem_tz que as comparacoes ja ganharam
(S-449/S-450/S-451): o front lia data invalida (NaN) no perfil e na
sincronia de destaques. Aware normaliza para UTC ingenuo + Z, igual
ao _iso_z do simulado (S-430); naive segue como estava.
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s460-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from app import main  # noqa: E402
from app.models import DestaqueTexto, User  # noqa: E402

# 09:00 em UTC-3 = 12:00 UTC
AWARE = datetime(2026, 12, 29, 9, 0,
                 tzinfo=timezone(timedelta(hours=-3)))


def test_usuario_criado_em_aware_iso_valido():
    u = User(id=7, email="aluno@exemplo.com", password_hash="x")
    u.created_at = AWARE
    out = main._usuario_out(u)
    assert out.criado_em == "2026-12-29T12:00:00Z", out.criado_em


def test_destaque_atualizado_em_aware_iso_valido():
    d = DestaqueTexto(client_id="c1", scope="lei:cf88:1", inicio=0, fim=5)
    d.atualizado_em = AWARE
    d.criado_em = AWARE
    out = main._destaque_out(d)
    assert out["atualizado_em"] == "2026-12-29T12:00:00Z", out


def test_naive_segue_igual():
    u = User(id=7, email="aluno@exemplo.com", password_hash="x")
    u.created_at = datetime(2026, 12, 29, 12, 0)
    assert main._usuario_out(u).criado_em == "2026-12-29T12:00:00Z"


if __name__ == "__main__":
    test_usuario_criado_em_aware_iso_valido()
    test_destaque_atualizado_em_aware_iso_valido()
    test_naive_segue_igual()
    print("S-460 OK")
