"""S-058: cabecalhos de seguranca nas respostas da API.

O front ja manda os dele (S-052/S-054/S-056), mas a API ao vivo
respondia sem X-Content-Type-Options, Referrer-Policy e
X-Frame-Options (so o arquivo de mapa ja mandava nosniff proprio).
Resposta JSON/arquivo da API aberta direto no navegador ficava sem
protecao contra sniffing de tipo e embutimento em iframe alheio.

Correcao: middleware mais externo com os tres cabecalhos via
setdefault (rota que ja define o seu, ex. SVG do mapa com CSP
sandbox, nao e sobrescrita), valendo tambem para erro 500 e
preflight CORS. Sem CSP generica na API: PDF/SVG inline do mapa
nao pode quebrar.
"""

import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s058-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

client = TestClient(app, raise_server_exceptions=False)


def _confere(r, rotulo):
    assert r.headers.get("x-content-type-options") == "nosniff", (rotulo, dict(r.headers))
    assert r.headers.get("referrer-policy") == "no-referrer", (rotulo, dict(r.headers))
    assert r.headers.get("x-frame-options") == "DENY", (rotulo, dict(r.headers))


def test_health_tem_cabecalhos():
    r = client.get("/health")
    assert r.status_code == 200, r.text
    _confere(r, "health")


def test_404_tem_cabecalhos():
    r = client.get("/rota-que-nao-existe-s058")
    assert r.status_code == 404, r.text
    _confere(r, "404")


def test_preflight_cors_tem_cabecalhos():
    r = client.options(
        "/health",
        headers={
            "Origin": "https://bancoiq.vercel.app",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert r.status_code == 200, r.text
    assert r.headers.get("access-control-allow-origin") == "https://bancoiq.vercel.app"
    _confere(r, "preflight")


def test_sem_csp_generica_na_api():
    # CSP na API quebraria PDF/SVG inline do mapa; quem define CSP
    # propria (SVG) continua mandando a dela via setdefault.
    r = client.get("/health")
    assert "content-security-policy" not in r.headers, dict(r.headers)


if __name__ == "__main__":
    test_health_tem_cabecalhos()
    test_404_tem_cabecalhos()
    test_preflight_cors_tem_cabecalhos()
    test_sem_csp_generica_na_api()
    print("S-058 ok")
