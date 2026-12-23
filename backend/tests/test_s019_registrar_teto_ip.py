"""S-019: cadastro em massa furava o teto de IA por usuario.

gerar_questoes/importar_ia tem teto por usuario (30/h, P0.2/S-018),
mas POST /auth/registrar nao tinha limite nenhum: um script criava
contas sem parar do mesmo IP e cada conta nova ganhava o teto
inteiro de IA/leitura, multiplicando o gasto da cota. Correcao:
recurso "registrar" (10/h) no mesmo limitador, chave pelo IP real
(_ip_real, ultimo do X-Forwarded-For, padrao P1.6), contando so
cadastro que vai criar conta (validacao e e-mail duplicado nao
queimam a cota de quem esta atras do mesmo NAT).
"""
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s019-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)
_RUN = uuid.uuid4().hex[:8]  # rodador chama __main__ e as funcoes no mesmo banco


def _registrar(email, ip):
    return client.post(
        "/auth/registrar",
        json={"email": email, "senha": "senha-de-teste-1", "nome": "Teste",
              "aceitou_termos": True},
        headers={"x-forwarded-for": f"1.2.3.4, {ip}"},
    )


def test_teto_registrar_por_ip_real():
    _RUN = uuid.uuid4().hex[:8]
    main._uso_recente.clear()
    teto = main._LIMITES_USO["registrar"]
    assert teto == 10
    for i in range(teto):
        r = _registrar(f"s019-{_RUN}-{i}@exemplo.com", "9.9.9.9")
        assert r.status_code == 200, (i, r.status_code, r.text)
    r = _registrar(f"s019-{_RUN}-extra@exemplo.com", "9.9.9.9")
    assert r.status_code == 429, (r.status_code, r.text)
    # outro IP real nao e afetado (o comeco do XFF e forjavel, nao conta)
    r = _registrar(f"s019-{_RUN}-outro-ip@exemplo.com", "8.8.8.8")
    assert r.status_code == 200, (r.status_code, r.text)
    main._uso_recente.clear()


def test_invalido_e_duplicado_nao_queimam_cota():
    _RUN = uuid.uuid4().hex[:8]
    main._uso_recente.clear()
    r = _registrar(f"s019-{_RUN}-base@exemplo.com", "7.7.7.7")
    assert r.status_code == 200, (r.status_code, r.text)
    for _ in range(15):
        r = _registrar(f"s019-{_RUN}-base@exemplo.com", "7.7.7.7")  # duplicado
        assert r.status_code == 409, (r.status_code, r.text)
        r = client.post("/auth/registrar",
                        json={"email": "invalido", "senha": "curta"},
                        headers={"x-forwarded-for": "1.2.3.4, 7.7.7.7"})
        assert r.status_code == 400, (r.status_code, r.text)
    r = _registrar(f"s019-{_RUN}-depois@exemplo.com", "7.7.7.7")
    assert r.status_code == 200, (r.status_code, r.text)
    main._uso_recente.clear()


if __name__ == "__main__":
    test_teto_registrar_por_ip_real()
    test_invalido_e_duplicado_nao_queimam_cota()
    print("test_s019 ok")
