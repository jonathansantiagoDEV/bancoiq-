"""S-021: IP real inconsistente no MCP e na API de agentes.

main.py e lgpd.py ja usam o criterio P1.6: atras do proxy do Render,
o IP real e o ULTIMO item do X-Forwarded-For (acrescentado pelo
proxy); o comeco da cadeia pode ser forjado pelo cliente.

- mcp_connector._ip pegava o PRIMEIRO item: girar um IP falso no
  comeco do header zerava o balde do rate limit por IP (240/min,
  inclusive na geracao de chave e na autenticacao da chave) e
  forjava o IP gravado na auditoria. O teto por chave continuava.
- agents._rate_ip/_audit usavam so request.client.host: atras do
  proxy isso e o IP do proxy, um balde unico de 120/min para todo
  mundo -- spam sem chave podia esgotar o balde e travar os agentes
  legitimos, e a auditoria nao distinguia origem.

Correcao: mesmo _ip_real (ultimo XFF, fallback client.host) nos dois.
"""
import os
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s021-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"

from app import agents, mcp_connector  # noqa: E402


def _req(xff=None, host="10.0.0.1"):
    headers = {"x-forwarded-for": xff} if xff else {}
    return SimpleNamespace(headers=headers,
                           client=SimpleNamespace(host=host))


def test_mcp_ip_e_o_ultimo_do_xff_nao_o_forjado():
    # cliente forja 1.2.3.4; proxy acrescenta o real 203.0.113.9
    assert mcp_connector._ip(_req("1.2.3.4, 203.0.113.9")) == "203.0.113.9"
    assert mcp_connector._ip(_req("203.0.113.9")) == "203.0.113.9"
    assert mcp_connector._ip(_req(None, host="192.0.2.7")) == "192.0.2.7"
    assert mcp_connector._ip(_req("  , 203.0.113.9 ")) == "203.0.113.9"


def test_agentes_ip_real_mesmo_criterio():
    assert agents._ip_real(_req("1.2.3.4, 203.0.113.9")) == "203.0.113.9"
    assert agents._ip_real(_req(None, host="192.0.2.7")) == "192.0.2.7"


def test_recuperar_senha_chave_usa_ip_real_nao_o_do_proxy():
    # chave e-mail|IP com IP do proxy = teto so por e-mail: atacante
    # queimava a cota de reset da vitima e ela nao conseguia pedir.
    from fastapi.testclient import TestClient

    from app.main import app
    from app.services import auth as auth_svc

    auth_svc._pedidos_reset.clear()
    client = TestClient(app, raise_server_exceptions=False)
    r = client.post("/auth/recuperar-senha",
                    json={"email": "vitima@exemplo.com"},
                    headers={"x-forwarded-for": "1.2.3.4, 203.0.113.9"})
    assert r.status_code == 200, (r.status_code, r.text)
    assert "vitima@exemplo.com|203.0.113.9" in auth_svc._pedidos_reset, \
        list(auth_svc._pedidos_reset)


def test_agentes_balde_por_ip_real_nao_pelo_proxy():
    agents._hits_ip.clear()
    # mesmo IP real, forjas diferentes no comeco: mesmo balde
    agents._rate_ip(_req("1.1.1.1, 203.0.113.9"))
    agents._rate_ip(_req("2.2.2.2, 203.0.113.9"))
    # IP real diferente atras do mesmo proxy: balde proprio
    agents._rate_ip(_req("1.1.1.1, 198.51.100.4"))
    assert len(agents._hits_ip["203.0.113.9"]) == 2
    assert len(agents._hits_ip["198.51.100.4"]) == 1
    assert "10.0.0.1" not in agents._hits_ip
