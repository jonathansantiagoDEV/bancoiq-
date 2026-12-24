"""S-178 leve L21 (reauditoria 2026-12-24): comportamento de rota critica.

A auditoria de 2026-12-23 apontou rotas criticas so com teste de teto
(rate-limit), sem teste de comportamento. Parte ja foi coberta desde
entao (reivindicar/colisao S-077, emoji do mapa S-138, sincronizar
offline S-177). Restavam sem comportamento:

- POST /provas/catalogo/{id}/importar: id fora do catalogo = 404 sem
  importar nada; prova ja no acervo do dono = 409 sem duplicar (e sem
  baixar da fonte oficial); falha no download oficial = 502 e nada
  entra no acervo.
- POST /auth/recuperar-senha: resposta generica identica com e sem
  conta (nao revela cadastro) e token nunca volta na resposta.
- POST /auth/redefinir-senha: token invalido = 400 generico; token
  valido troca a senha uma unica vez (reuso = 400), senha antiga para
  de entrar e a nova entra.

So teste novo, nenhuma mudanca de producao: se algum comportamento
regredir, este arquivo acusa.
"""
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s178-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Question, User  # noqa: E402
from app.services import auth as auth_svc, catalogo  # noqa: E402

client = TestClient(app, raise_server_exceptions=False)


def _visitante():
    return f"s178v{uuid.uuid4().hex[:10]}"


def _conta(ip):
    run = uuid.uuid4().hex[:8]
    r = client.post(
        "/auth/registrar",
        json={"email": f"s178-{run}@exemplo.com", "senha": "senha-de-teste-1",
              "nome": "Teste", "aceitou_termos": True},
        headers={"x-forwarded-for": f"1.2.3.4, {ip}"})
    assert r.status_code == 200, (r.status_code, r.text)
    return run, r.json()


# ------------------------------------------------------- catalogo/importar
def test_catalogo_importar_id_inexistente_404():
    r = client.post(
        f"/provas/catalogo/prova-que-nao-existe/importar?aluno={_visitante()}",
        headers={"x-forwarded-for": "1.2.3.4, 9.9.8.1"})
    assert r.status_code == 404, (r.status_code, r.text[:300])
    print("test_catalogo_importar_id_inexistente_404 OK")


def test_catalogo_importar_ja_no_acervo_409_sem_duplicar():
    prova = catalogo.carregar_catalogo()[0]
    aluno = _visitante()
    db = SessionLocal()
    try:
        db.add(Question(owner_id=f"aluno:{aluno}", fonte="oficial_fcc",
                        orgao=prova["orgao"], cargo=prova["cargo"],
                        year=prova["ano"], subject="Português",
                        statement="Questao ja importada desta prova",
                        option_a="a", option_b="b", correct_option="A"))
        db.commit()
        antes = db.query(Question).filter_by(
            owner_id=f"aluno:{aluno}").count()
    finally:
        db.close()
    # se tentasse baixar da fonte, o teste acusaria: download proibido aqui
    original = catalogo.baixar_oficial
    catalogo.baixar_oficial = lambda p: (_ for _ in ()).throw(
        AssertionError("nao devia baixar prova ja no acervo"))
    try:
        r = client.post(
            f"/provas/catalogo/{prova['id']}/importar?aluno={aluno}",
            headers={"x-forwarded-for": "1.2.3.4, 9.9.8.2"})
    finally:
        catalogo.baixar_oficial = original
    assert r.status_code == 409, (r.status_code, r.text[:300])
    db = SessionLocal()
    try:
        depois = db.query(Question).filter_by(
            owner_id=f"aluno:{aluno}").count()
    finally:
        db.close()
    assert depois == antes, (antes, depois)
    print("test_catalogo_importar_ja_no_acervo_409_sem_duplicar OK")


def test_catalogo_importar_download_falha_502_nada_entra():
    prova = catalogo.carregar_catalogo()[1]
    aluno = _visitante()

    def _falha(p):
        raise catalogo.DownloadOficialError(
            "Fonte oficial fora do ar (teste).")

    original = catalogo.baixar_oficial
    catalogo.baixar_oficial = _falha
    try:
        r = client.post(
            f"/provas/catalogo/{prova['id']}/importar?aluno={aluno}",
            headers={"x-forwarded-for": "1.2.3.4, 9.9.8.3"})
    finally:
        catalogo.baixar_oficial = original
    assert r.status_code == 502, (r.status_code, r.text[:300])
    db = SessionLocal()
    try:
        assert db.query(Question).filter_by(
            owner_id=f"aluno:{aluno}").count() == 0
    finally:
        db.close()
    print("test_catalogo_importar_download_falha_502_nada_entra OK")


# ------------------------------------------------------- recuperar/redefinir
def test_recuperar_senha_resposta_generica_com_e_sem_conta():
    run, _conta_json = _conta("9.9.8.4")
    com_conta = client.post(
        "/auth/recuperar-senha",
        json={"email": f"s178-{run}@exemplo.com"},
        headers={"x-forwarded-for": "1.2.3.4, 9.9.8.5"})
    sem_conta = client.post(
        "/auth/recuperar-senha",
        json={"email": f"s178-ninguem-{run}@exemplo.com"},
        headers={"x-forwarded-for": "1.2.3.4, 9.9.8.6"})
    assert com_conta.status_code == 200, com_conta.text[:300]
    assert sem_conta.status_code == 200, sem_conta.text[:300]
    # mesma resposta nos dois casos: nao revela se o e-mail tem conta,
    # e nenhum token volta no corpo
    assert com_conta.json() == sem_conta.json(), (
        com_conta.json(), sem_conta.json())
    assert "token" not in com_conta.text.lower()
    print("test_recuperar_senha_resposta_generica_com_e_sem_conta OK")


def test_redefinir_senha_token_uso_unico_e_troca_login():
    run, _conta_json = _conta("9.9.8.7")
    email = f"s178-{run}@exemplo.com"
    # token invalido: 400 generico
    r = client.post(
        "/auth/redefinir-senha",
        json={"token": "token-inventado-123", "nova_senha": "nova-senha-2"},
        headers={"x-forwarded-for": "1.2.3.4, 9.9.8.8"})
    assert r.status_code == 400, (r.status_code, r.text[:300])
    # token valido (o que iria por e-mail): troca uma vez
    db = SessionLocal()
    try:
        user = db.query(User).filter_by(email=email).first()
        assert user is not None
        token = auth_svc.criar_token_reset(db, user)
    finally:
        db.close()
    r = client.post(
        "/auth/redefinir-senha",
        json={"token": token, "nova_senha": "nova-senha-2"},
        headers={"x-forwarded-for": "1.2.3.4, 9.9.8.9"})
    assert r.status_code == 200, (r.status_code, r.text[:300])
    # reuso do mesmo token: 400
    r = client.post(
        "/auth/redefinir-senha",
        json={"token": token, "nova_senha": "outra-senha-3"},
        headers={"x-forwarded-for": "1.2.3.4, 9.9.8.10"})
    assert r.status_code == 400, (r.status_code, r.text[:300])
    # senha antiga nao entra mais; a nova entra
    r = client.post(
        "/auth/entrar",
        json={"email": email, "senha": "senha-de-teste-1"},
        headers={"x-forwarded-for": "1.2.3.4, 9.9.8.11"})
    assert r.status_code != 200, (r.status_code, r.text[:300])
    r = client.post(
        "/auth/entrar",
        json={"email": email, "senha": "nova-senha-2"},
        headers={"x-forwarded-for": "1.2.3.4, 9.9.8.12"})
    assert r.status_code == 200, (r.status_code, r.text[:300])
    print("test_redefinir_senha_token_uso_unico_e_troca_login OK")


if __name__ == "__main__":
    test_catalogo_importar_id_inexistente_404()
    test_catalogo_importar_ja_no_acervo_409_sem_duplicar()
    test_catalogo_importar_download_falha_502_nada_entra()
    test_recuperar_senha_resposta_generica_com_e_sem_conta()
    test_redefinir_senha_token_uso_unico_e_troca_login()
    print("S-178 OK")
