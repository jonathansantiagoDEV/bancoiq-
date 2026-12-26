"""S-261: excluir conta email_verificado sem senha.

Conta de senha que vinculou o Google (email_verificado=True)
podia ser excluida so digitando o e-mail — quem rouba a sessao
sabe o e-mail (/auth/eu) e apaga a conta sem provar a senha.
Correcao: senha_definida marca quem tem senha conhecida
(cadastro, vinculo Google com senha atual, redefinir senha);
essas contas exigem a senha para excluir. Conta criada so pelo
Google (senha aleatoria desconhecida, senha_definida=False)
segue excluindo com o e-mail digitado. Conta legada (NULL,
anterior a marca) mantem o caminho antigo para nao travar
exclusao de quem nunca teve senha conhecida.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s261-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.lgpd import router  # noqa: E402
from app.models import User  # noqa: E402
from app.services import auth as auth_svc  # noqa: E402

Base.metadata.create_all(bind=engine)
app = FastAPI()
app.include_router(router)
client = TestClient(app)
db = SessionLocal()


def _conta(email, senha, **kw):
    u = User(email=email, name="Teste",
             password_hash=auth_svc.hash_senha(senha), **kw)
    db.add(u)
    db.commit()
    db.refresh(u)
    token, _ = auth_svc.criar_sessao(db, u)
    return u, {"authorization": f"Bearer {token}"}


def test_vinculada_com_senha_exige_senha():
    u, cab = _conta("vinculada@exemplo.com", "senha-real-1",
                    email_verificado=True, senha_definida=True)
    uid = u.id
    r = client.post("/auth/minha-conta/excluir", headers=cab, json={
        "confirmacao": "EXCLUIR", "email": "vinculada@exemplo.com"})
    assert r.status_code == 401, r.text
    assert db.get(User, uid) is not None
    r = client.post("/auth/minha-conta/excluir", headers=cab, json={
        "confirmacao": "EXCLUIR", "senha": "senha-real-1"})
    assert r.status_code == 200, r.text
    db.expire_all(); assert db.get(User, uid) is None


def test_so_google_exclui_com_email():
    u, cab = _conta("sogoogle@exemplo.com", "aleatoria-desconhecida",
                    email_verificado=True, senha_definida=False)
    uid = u.id
    r = client.post("/auth/minha-conta/excluir", headers=cab, json={
        "confirmacao": "EXCLUIR", "email": "sogoogle@exemplo.com"})
    assert r.status_code == 200, r.text
    db.expire_all(); assert db.get(User, uid) is None


def test_legada_sem_marca_mantem_caminho_antigo():
    u, cab = _conta("legada@exemplo.com", "senha-real-2",
                    email_verificado=True, senha_definida=None)
    uid = u.id
    r = client.post("/auth/minha-conta/excluir", headers=cab, json={
        "confirmacao": "EXCLUIR", "email": "legada@exemplo.com"})
    assert r.status_code == 200, r.text
    db.expire_all(); assert db.get(User, uid) is None


def test_sem_verificado_sem_senha_nao_exclui():
    u, cab = _conta("comum@exemplo.com", "senha-real-3",
                    email_verificado=False, senha_definida=True)
    uid = u.id
    r = client.post("/auth/minha-conta/excluir", headers=cab, json={
        "confirmacao": "EXCLUIR", "email": "comum@exemplo.com"})
    assert r.status_code == 401, r.text
    assert db.get(User, uid) is not None


if __name__ == "__main__":
    test_vinculada_com_senha_exige_senha()
    test_so_google_exclui_com_email()
    test_legada_sem_marca_mantem_caminho_antigo()
    test_sem_verificado_sem_senha_nao_exclui()
    print("s261 ok")
