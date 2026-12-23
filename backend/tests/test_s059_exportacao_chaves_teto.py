"""S-059: teto na exportacao LGPD e nas chaves MCP (listar/revogar).

Varredura fora do main.py: GET /auth/meus-dados monta a conta
inteira (15 tabelas + simulados + JSON indentado) sem limite
nenhum — conta logada em loop forcava banco/CPU sem parar, e o
uso legitimo e baixar uma vez. GET /mcp/chaves e
DELETE /mcp/chaves/{id} tambem nao tinham teto (gerar chave ja
tinha _rate_ip). Correcao: exportacao 10/h por conta; listar e
revogar chave passam pelo _rate_ip existente.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s059-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app import lgpd as lgpd_mod  # noqa: E402
from app import mcp_connector as mcp_mod  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402
from app.services import auth as auth_svc  # noqa: E402

client = TestClient(app, raise_server_exceptions=False)

db = SessionLocal()
ana = User(email="ana-s059@exemplo.com", name="Ana",
           password_hash=auth_svc.hash_senha("senha-da-ana"))
bia = User(email="bia-s059@exemplo.com", name="Bia",
           password_hash=auth_svc.hash_senha("senha-da-bia"))
db.add_all([ana, bia])
db.commit()
for u in (ana, bia):
    db.refresh(u)
token_ana, _ = auth_svc.criar_sessao(db, ana)
token_bia, _ = auth_svc.criar_sessao(db, bia)
db.close()

H_ANA = {"Authorization": f"Bearer {token_ana}"}
H_BIA = {"Authorization": f"Bearer {token_bia}"}


def test_exportacao_tem_teto_por_conta():
    lgpd_mod._exportacoes_recentes.clear()  # rodador chama 2x
    # Sem login continua 401 e nao queima cota de ninguem.
    assert client.get("/auth/meus-dados").status_code == 401
    for i in range(10):
        r = client.get("/auth/meus-dados", headers=H_ANA)
        assert r.status_code == 200, (i, r.status_code, r.text[:200])
    r = client.get("/auth/meus-dados", headers=H_ANA)
    assert r.status_code == 429, (r.status_code, r.text[:200])
    # Outra conta nao e afetada pelo teto da Ana.
    r = client.get("/auth/meus-dados", headers=H_BIA)
    assert r.status_code == 200, (r.status_code, r.text[:200])


def test_chaves_mcp_listar_e_revogar_tem_teto():
    mcp_mod._hits_ip.clear()  # rodador chama 2x
    # _rate_ip existente: 240/min por IP. Listar em loop tem que
    # bater no teto em vez de consultar o banco sem parar.
    codigos = [client.get("/mcp/chaves", headers=H_BIA).status_code
               for _ in range(245)]
    assert codigos[0] == 200, codigos[:5]
    assert 429 in codigos, codigos[-5:]
    # Revogar id inexistente tambem passa pelo teto (IP ja no limite).
    r = client.delete("/mcp/chaves/999999", headers=H_BIA)
    assert r.status_code == 429, (r.status_code, r.text[:200])


if __name__ == "__main__":
    test_exportacao_tem_teto_por_conta()
    test_chaves_mcp_listar_e_revogar_tem_teto()
    print("S-059 ok")
