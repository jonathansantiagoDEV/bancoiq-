import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.models import User
from app.services import auth as auth_svc

def test_password_hash_blob_legado_confere_a_senha_certa():
    # Hash gravado como BLOB (coluna antiga sem tipo forte, padrao
    # S-744) nunca conferia: split("$") em bytes caia no except e o
    # dono ficava trancado fora mesmo com a senha certa.
    guardado = auth_svc.hash_senha("senha-correta-123")
    assert auth_svc.conferir_senha("senha-correta-123", guardado) is True
    assert auth_svc.conferir_senha(
        "senha-correta-123", guardado.encode("utf-8")) is True
    assert auth_svc.conferir_senha(
        "senha-errada-123", guardado.encode("utf-8")) is False
    # Lixo em bytes continua recusado, sem erro.
    assert auth_svc.conferir_senha("senha-correta-123", b"lixo") is False
    assert auth_svc.conferir_senha("senha-correta-123", b"\xff\xfe") is False

def test_login_com_hash_blob_pelo_conferir_ou_queimar():
    guardado = auth_svc.hash_senha("senha-correta-123").encode("utf-8")
    user = User(email="comprador@exemplo.com", name="Teste",
                password_hash=guardado, email_verificado=True)
    assert auth_svc.conferir_ou_queimar("senha-correta-123", user) is True
    assert auth_svc.conferir_ou_queimar("outra-senha-123", user) is False
