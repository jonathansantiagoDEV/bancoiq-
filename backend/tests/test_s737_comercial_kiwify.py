"""S-737: fechar visitante + venda Kiwify (ordem John 2026-12-30 20:52).

Prova funcional com banco descartavel: visitante sem dados, conta sem
compra bloqueada, compra sintetica assinada libera, cancelamento/
reembolso bloqueia, webhook assinatura invalida recusado e repetido
idempotente, 2a sessao derruba a 1a, admin (1a conta) sempre liberado.
"""
import hashlib
import hmac
import json
import os
import tempfile

os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + tempfile.mktemp(suffix="-s737.db"))
os.environ.setdefault("SEED_ACERVO", "false")
os.environ.setdefault("BANCOIQ_KEEPALIVE", "0")
os.environ.setdefault("BANCOIQ_BOOT_SYNC", "1")
TOKEN_WH = "token-teste-s737"
os.environ.setdefault("KIWIFY_WEBHOOK_TOKEN", TOKEN_WH)

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

client = TestClient(app, raise_server_exceptions=False)


def _registrar(email):
    r = client.post("/auth/registrar", json={
        "email": email, "senha": "senha-teste-123", "nome": "Teste",
        "aceitou_termos": True})
    assert r.status_code == 200, r.text
    return r.json()


def _webhook(payload, token=TOKEN_WH):
    corpo = json.dumps(payload).encode()
    sig = hmac.new(token.encode(), corpo, hashlib.sha1).hexdigest()
    return client.post(f"/webhooks/kiwify?signature={sig}", content=corpo,
                       headers={"Content-Type": "application/json"})


def test_fluxo_comercial_completo():
    # visitante: sem login, nenhuma rota de dados entrega
    for rota in ("/questions?aluno=visitante123", "/lei-seca",
                 "/stats?aluno=visitante123", "/banco/status"):
        r = client.get(rota)
        assert r.status_code == 401, (rota, r.status_code, r.text[:200])
    assert client.get("/health").status_code == 200
    assert client.get("/comercial/status").status_code == 200

    # admin = primeira conta: liberado sem compra (nunca trancar o John)
    admin = _registrar("admin-s737@exemplo.com")
    assert admin["usuario"]["acesso_liberado"] is True
    h_admin = {"Authorization": f"Bearer {admin['token']}"}
    assert client.get("/questions", headers=h_admin).status_code == 200

    # conta comum sem compra: loga, mas nao acessa dados
    comum = _registrar("compradora-s737@exemplo.com")
    assert comum["usuario"]["acesso_liberado"] is False
    h = {"Authorization": f"Bearer {comum['token']}"}
    r = client.get("/questions", headers=h)
    assert r.status_code == 403 and r.json().get("codigo") == "sem_acesso"
    assert client.get("/auth/eu", headers=h).status_code == 200

    # webhook assinatura invalida: recusado, nada libera
    payload = {"webhook_event_type": "order_approved",
               "order_id": "pedido-s737-1", "order_status": "paid",
               "Customer": {"email": "Compradora-S737@Exemplo.com"}}
    assert _webhook(payload, token="errado").status_code == 401
    assert client.get("/questions", headers=h).status_code == 403

    # compra aprovada assinada libera (e-mail normalizado)
    r = _webhook(payload)
    assert r.status_code == 200, r.text
    assert client.get("/questions", headers=h).status_code == 200
    eu = client.get("/auth/eu", headers=h).json()
    assert eu["acesso_liberado"] is True

    # repetido: idempotente, continua liberado
    r = _webhook(payload)
    assert r.status_code == 200 and r.json().get("duplicado") is True
    assert client.get("/questions", headers=h).status_code == 200

    # 1 sessao ativa: login novo derruba o anterior com aviso claro
    r2 = client.post("/auth/entrar", json={
        "email": "compradora-s737@exemplo.com", "senha": "senha-teste-123"})
    assert r2.status_code == 200, r2.text
    h2 = {"Authorization": f"Bearer {r2.json()['token']}"}
    r = client.get("/questions", headers=h)
    assert r.status_code == 401
    assert "um aparelho por vez" in r.json().get("detail", "")
    assert client.get("/questions", headers=h2).status_code == 200

    # reembolso bloqueia
    r = _webhook({"webhook_event_type": "order_refunded",
                  "order_id": "pedido-s737-1", "order_status": "refunded",
                  "Customer": {"email": "compradora-s737@exemplo.com"}})
    assert r.status_code == 200, r.text
    assert client.get("/questions", headers=h2).status_code == 403

    # renovacao de assinatura libera ate access_until; cancelamento
    # mantem periodo pago; chargeback corta na hora
    futuro = "2999-01-01T00:00:00Z"
    r = _webhook({"webhook_event_type": "subscription_renewed",
                  "order_id": "pedido-s737-2", "order_status": "paid",
                  "subscription_id": "sub-s737",
                  "Customer": {"email": "compradora-s737@exemplo.com"},
                  "Subscription": {"status": "active",
                                   "customer_access": {
                                       "has_access": True,
                                       "access_until": futuro}}})
    assert r.status_code == 200, r.text
    assert client.get("/questions", headers=h2).status_code == 200
    r = _webhook({"webhook_event_type": "subscription_canceled",
                  "order_id": "pedido-s737-2", "order_status": "paid",
                  "subscription_id": "sub-s737",
                  "Customer": {"email": "compradora-s737@exemplo.com"},
                  "Subscription": {"status": "canceled",
                                   "customer_access": {
                                       "has_access": True,
                                       "access_until": futuro}}})
    assert r.status_code == 200, r.text
    assert client.get("/questions", headers=h2).status_code == 200
    r = _webhook({"webhook_event_type": "chargeback",
                  "order_id": "pedido-s737-2", "order_status": "chargedback",
                  "subscription_id": "sub-s737",
                  "Customer": {"email": "compradora-s737@exemplo.com"}})
    assert r.status_code == 200, r.text
    assert client.get("/questions", headers=h2).status_code == 403

    # admin segue liberado no fim de tudo
    assert client.get("/questions", headers=h_admin).status_code == 200
