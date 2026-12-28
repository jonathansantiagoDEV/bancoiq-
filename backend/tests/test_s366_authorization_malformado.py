"""S-366: Authorization presente mas malformado caia no visitante.

aluno_id so extrai token de "Bearer <token>"; cabecalho presente
sem esse formato ("Bearer" pelado, "Token abc", token cru) virava
token vazio e a rota seguia como aluno:<id> do ?aluno=, contra a
regra da propria docstring (token presente invalido = 401, nunca
cair silenciosamente no progresso do aparelho). Sem cabecalho,
visitante segue normal.
"""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-b3-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["SEED_ACERVO"] = "false"; os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"
from fastapi.testclient import TestClient  # noqa: E402
from app import main as main_mod  # noqa: E402
client = TestClient(main_mod.app, raise_server_exceptions=False)
ALUNO = {"aluno": "aparelhob3"}


def test_authorization_malformado_e_401_nao_visitante():
    for cabecalho in ("Bearer", "Bearer ", "Token abc123",
                      "abc123token-cru", "Basic dXNlcjpwYXNz"):
        r = client.get("/attempts/resumo", params=ALUNO,
                       headers={"authorization": cabecalho})
        assert r.status_code == 401, (cabecalho, r.status_code, r.text)


def test_sem_cabecalho_visitante_e_bearer_invalido_401():
    r = client.get("/attempts/resumo", params=ALUNO)
    assert r.status_code == 200, r.text
    r = client.get("/attempts/resumo", params=ALUNO,
                   headers={"authorization": "Bearer token-que-nao-existe"})
    assert r.status_code == 401, r.text
