"""S-318: nova_senha >1024 no reset caia no generico "Link
invalido ou expirado" (o token nem era consumido), mandando o
aluno pedir link novo a toa. Mensagem propria de senha longa
demais antes de tocar no token, padrao do cadastro (S-152).
Senha curta segue com a mensagem propria; token ruim com senha
valida segue generico.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s318-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/s318.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

client = TestClient(app, raise_server_exceptions=False)


def test_senha_longa_mensagem_propria():
    r = client.post("/auth/redefinir-senha", json={
        "token": "token-qualquer", "nova_senha": "x" * 1025})
    assert r.status_code == 400, r.text
    detalhe = r.json().get("detail", "")
    assert "longa demais" in detalhe and "1024" in detalhe, detalhe
    assert "Link inválido" not in detalhe, detalhe


def test_token_ruim_senha_valida_segue_generico():
    r = client.post("/auth/redefinir-senha", json={
        "token": "token-inexistente", "nova_senha": "senha-valida-123"})
    assert r.status_code == 400, r.text
    assert "Link inválido ou expirado" in r.json().get("detail", ""), r.text
