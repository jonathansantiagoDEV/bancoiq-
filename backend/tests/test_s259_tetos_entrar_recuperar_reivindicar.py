"""S-259: entrar/recuperar-senha/reivindicar sem teto no caminho feliz.

O freio de falhas do login nao cobre entrar com sucesso em loop
(cria sessao nova a cada chamada); o freio de reset e por
email|IP, entao rodar e-mails escapava (consulta ao banco e, com
SMTP, e-mail para vitimas em massa); reivindicar aparelho ja
vinculado a propria conta repetia a varredura de migracao inteira
sem cota (so vinculo novo tinha teto, S-030).

Tetos generosos por hora: entrar 300 pelo IP real (NAT de escola),
recuperar_senha 60 pelo IP real, reivindicar_repete 60 pela conta.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s259-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)


def _cab(ip, token=None):
    h = {"x-forwarded-for": f"1.2.3.4, {ip}"}
    if token:
        h["authorization"] = f"Bearer {token}"
    return h


def _com_teto(recurso, teto, fn):
    assert main._LIMITES_USO[recurso] == teto, recurso
    main._LIMITES_USO[recurso] = 2
    try:
        fn()
    finally:
        main._LIMITES_USO[recurso] = teto


def test_entrar_sucesso_tem_teto_por_ip():
    r = client.post("/auth/registrar", headers=_cab("10.0.0.1"), json={
        "email": "s259@exemplo.com", "nome": "S259",
        "senha": "senha-s259-ok", "aceitou_termos": True})
    assert r.status_code == 200, r.text

    def chamadas():
        for _ in range(2):
            r = client.post("/auth/entrar", headers=_cab("10.0.0.2"), json={
                "email": "s259@exemplo.com", "senha": "senha-s259-ok"})
            assert r.status_code == 200, r.text
        r = client.post("/auth/entrar", headers=_cab("10.0.0.2"), json={
            "email": "s259@exemplo.com", "senha": "senha-s259-ok"})
        assert r.status_code == 429, r.text
        # outro IP nao paga pelo abuso deste
        r = client.post("/auth/entrar", headers=_cab("10.0.0.3"), json={
            "email": "s259@exemplo.com", "senha": "senha-s259-ok"})
        assert r.status_code == 200, r.text
    _com_teto("entrar", 300, chamadas)


def test_recuperar_rodando_emails_tem_teto_por_ip():
    def chamadas():
        for i in range(2):
            r = client.post("/auth/recuperar-senha",
                            headers=_cab("10.0.1.2"),
                            json={"email": f"vitima{i}@exemplo.com"})
            assert r.status_code == 200, r.text
        r = client.post("/auth/recuperar-senha", headers=_cab("10.0.1.2"),
                        json={"email": "vitima9@exemplo.com"})
        assert r.status_code == 429, r.text
        r = client.post("/auth/recuperar-senha", headers=_cab("10.0.1.3"),
                        json={"email": "vitima9@exemplo.com"})
        assert r.status_code == 200, r.text
    _com_teto("recuperar_senha", 60, chamadas)


def test_reivindicar_repetido_tem_teto_pela_conta():
    r = client.post("/auth/registrar", headers=_cab("10.0.2.1"), json={
        "email": "s259b@exemplo.com", "nome": "S259B",
        "senha": "senha-s259-ok", "aceitou_termos": True})
    assert r.status_code == 200, r.text
    token = r.json()["token"]
    r = client.post("/auth/reivindicar", headers=_cab("10.0.2.1", token),
                    json={"aluno": "aparelho-s259"})
    assert r.status_code == 200, r.text

    def chamadas():
        for _ in range(2):
            r = client.post("/auth/reivindicar",
                            headers=_cab("10.0.2.1", token),
                            json={"aluno": "aparelho-s259"})
            assert r.status_code == 200, r.text
        r = client.post("/auth/reivindicar",
                        headers=_cab("10.0.2.1", token),
                        json={"aluno": "aparelho-s259"})
        assert r.status_code == 429, r.text
    _com_teto("reivindicar_repete", 60, chamadas)


if __name__ == "__main__":
    test_entrar_sucesso_tem_teto_por_ip()
    test_recuperar_rodando_emails_tem_teto_por_ip()
    test_reivindicar_repetido_tem_teto_pela_conta()
    print("s259 ok")
