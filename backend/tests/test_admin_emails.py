"""Admin do acervo por ADMIN_EMAILS (auditoria item 9).

Sem a variável: regra antiga, menor User.id (conta do John) é admin —
configurar depois nunca tranca o dono. Com ADMIN_EMAILS: só conta com
e-mail na lista (sem caixa) é admin, mesmo não sendo a primeira; quem
não está na lista perde o admin mesmo sendo a primeira conta (por isso
o e-mail do dono precisa entrar na lista ao configurar). Visitante e
id inválido nunca são admin. Nenhuma credencial nova envolvida.
SQLite temporário, dados falsos. Roda: python tests/test_admin_emails.py
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="editalize-admin-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["BANCOIQ_KEEPALIVE"] = "0"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"
os.environ.pop("ADMIN_EMAILS", None)

from app import main as main_mod  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.models import User  # noqa: E402


def main():
    with SessionLocal() as db:
        dono = User(email="dono@exemplo.com", name="Dono", password_hash="x")
        outra = User(email="outra@exemplo.com", name="Outra", password_hash="x")
        db.add_all([dono, outra])
        db.commit()
        db.refresh(dono)
        db.refresh(outra)
        assert dono.id < outra.id

        # sem ADMIN_EMAILS: fallback menor id preserva o dono atual
        main_mod.settings.admin_emails = ""
        assert main_mod._eh_admin(db, f"user:{dono.id}") is True
        assert main_mod._eh_admin(db, f"user:{outra.id}") is False

        # com ADMIN_EMAILS: vale a lista (sem caixa, com espaços)
        main_mod.settings.admin_emails = " Outra@Exemplo.com , dono@exemplo.com "
        assert main_mod._eh_admin(db, f"user:{dono.id}") is True
        assert main_mod._eh_admin(db, f"user:{outra.id}") is True

        # lista sem a primeira conta: ela deixa de ser admin (a
        # configuração manda; documentado para incluir o dono na lista)
        main_mod.settings.admin_emails = "outra@exemplo.com"
        assert main_mod._eh_admin(db, f"user:{dono.id}") is False
        assert main_mod._eh_admin(db, f"user:{outra.id}") is True

        # visitante, id inválido e conta inexistente nunca são admin
        for dono_str in ("aluno:abc12345", "user:xyz", "user:999999", ""):
            assert main_mod._eh_admin(db, dono_str) is False, dono_str
        main_mod.settings.admin_emails = ""
        assert main_mod._eh_admin(db, "aluno:abc12345") is False
    print("ADMIN OK: ADMIN_EMAILS manda quando configurado, fallback "
          "menor id sem a variável, visitante nunca admin")


if __name__ == "__main__":
    main()
