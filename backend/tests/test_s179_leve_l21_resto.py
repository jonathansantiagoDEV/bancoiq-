"""S-179 leve L21-resto (reauditoria 2026-12-24): comportamento das
rotas criticas que restavam so com teste de teto (rate-limit):

- API de agentes: sem chave/chave errada = 401; mengao cria (201) e
  repetir a mesma idempotency_key devolve a mesma tarefa (200, sem
  duplicar); spider nao cria (403, sem escopo); claim uma vez, segundo
  claim = 409; respond sem claim/do outro agente = 403/409; respond
  done fecha e nao aceita segundo respond nem novo claim (409);
  historico guarda a entrega.
- GET /imports/{id}/preview: dono le o trecho com total; outro
  visitante = 404 (nao vaza arquivo alheio); start/chars recortam.
- GET /mapas/{id}/arquivo: dono recebe os bytes com nosniff; SVG leva
  CSP sandbox; outro visitante = 404.
- POST /edital/mapear: sem login = 401; logado com texto curto = 400
  sem salvar nada; arquivo de formato nao aceito = 400.

So teste novo, nenhuma mudanca de producao.
"""
import hashlib
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s179-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/s179.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
os.environ["AGENT_KEY_SPIDER"] = "chave-de-teste-spider-s179"
os.environ["AGENT_KEY_MENGAO"] = "chave-de-teste-mengao-s179"

from fastapi.testclient import TestClient  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import MapaMental, SourceFile  # noqa: E402

client = TestClient(app, raise_server_exceptions=False)
SPIDER = {"x-agent-key": "chave-de-teste-spider-s179"}
MENGAO = {"x-agent-key": "chave-de-teste-mengao-s179"}


def _visitante():
    return f"s179v{uuid.uuid4().hex[:10]}"


# ------------------------------------------------------------ agentes
def test_agentes_sem_chave_ou_chave_errada_401():
    assert client.get("/agents/tasks").status_code == 401
    r = client.get("/agents/tasks", headers={"x-agent-key": "errada"})
    assert r.status_code == 401, (r.status_code, r.text[:200])
    print("test_agentes_sem_chave_ou_chave_errada_401 OK")


def test_agentes_criar_claim_respond_ciclo_completo():
    idem = f"s179-{uuid.uuid4().hex[:12]}"
    corpo = {"idempotency_key": idem, "type": "correction",
             "title": "Tarefa de teste S-179", "body": "corpo"}
    # spider nao tem escopo de criar
    r = client.post("/agents/tasks", json=corpo, headers=SPIDER)
    assert r.status_code == 403, (r.status_code, r.text[:200])
    r = client.post("/agents/tasks", json=corpo, headers=MENGAO)
    assert r.status_code == 201, (r.status_code, r.text[:300])
    tarefa = r.json()
    assert tarefa["status"] == "pending" and tarefa["sender"] == "mengao"
    # repetir a mesma idempotency_key: mesma tarefa, sem duplicar
    r2 = client.post("/agents/tasks", json=corpo, headers=MENGAO)
    assert r2.status_code == 200 and r2.json()["id"] == tarefa["id"], r2.text[:300]
    tid = tarefa["id"]
    # respond antes do claim: 409
    r = client.post(f"/agents/tasks/{tid}/responses",
                    json={"body": "cedo demais", "result": "done"},
                    headers=SPIDER)
    assert r.status_code == 409, (r.status_code, r.text[:200])
    # mengao nao tem escopo de claim nem de respond
    assert client.post(f"/agents/tasks/{tid}/claim",
                       headers=MENGAO).status_code == 403
    # claim do spider uma vez; segundo claim 409
    r = client.post(f"/agents/tasks/{tid}/claim", headers=SPIDER)
    assert r.status_code == 200, (r.status_code, r.text[:300])
    assert r.json()["status"] == "claimed"
    assert r.json()["claimed_by"] == "spider"
    assert r.json()["attempts"] == 1
    assert client.post(f"/agents/tasks/{tid}/claim",
                       headers=SPIDER).status_code == 409
    # result invalido 422 sem fechar a tarefa
    r = client.post(f"/agents/tasks/{tid}/responses",
                    json={"body": "x", "result": "talvez"}, headers=SPIDER)
    assert r.status_code == 422, (r.status_code, r.text[:200])
    # respond done fecha; segundo respond e novo claim 409
    r = client.post(f"/agents/tasks/{tid}/responses",
                    json={"body": "entrega S-179", "result": "done"},
                    headers=SPIDER)
    assert r.status_code == 200 and r.json()["status"] == "done", r.text[:300]
    assert client.post(f"/agents/tasks/{tid}/responses",
                       json={"body": "de novo", "result": "done"},
                       headers=SPIDER).status_code == 409
    assert client.post(f"/agents/tasks/{tid}/claim",
                       headers=SPIDER).status_code == 409
    # historico guarda a entrega
    r = client.get(f"/agents/tasks/{tid}", headers=SPIDER)
    assert r.status_code == 200, (r.status_code, r.text[:200])
    entregas = [h for h in r.json()["history"] if h["kind"] == "entrega"]
    assert entregas and entregas[-1]["body"] == "entrega S-179", r.text[:300]
    print("test_agentes_criar_claim_respond_ciclo_completo OK")


# ------------------------------------------------------------ preview
def test_preview_so_do_dono_e_recorta():
    dono, outro = _visitante(), _visitante()
    texto = "abcdefghij" * 10
    db = SessionLocal()
    try:
        f = SourceFile(owner_id=f"aluno:{dono}", original_name="prova.pdf",
                       stored_path="x/prova.pdf", mime_type="application/pdf",
                       sha256=hashlib.sha256(texto.encode()).hexdigest(),
                       extracted_text=texto)
        db.add(f)
        db.commit()
        fid = f.id
    finally:
        db.close()
    r = client.get(f"/imports/{fid}/preview?aluno={dono}&start=10&chars=5")
    assert r.status_code == 200, (r.status_code, r.text[:300])
    assert r.json() == {"total_characters": 100, "text": "abcde"}, r.text[:300]
    r = client.get(f"/imports/{fid}/preview?aluno={outro}")
    assert r.status_code == 404, (r.status_code, r.text[:200])
    print("test_preview_so_do_dono_e_recorta OK")


# ------------------------------------------------------------ mapa/arquivo
def test_mapa_arquivo_so_do_dono_e_svg_com_sandbox():
    dono, outro = _visitante(), _visitante()
    svg = b"<svg xmlns='http://www.w3.org/2000/svg'><script>1</script></svg>"
    db = SessionLocal()
    try:
        m = MapaMental(owner_id=f"aluno:{dono}", titulo="Mapa",
                       nome_original="mapa.svg",
                       content_type="image/svg+xml", tamanho=len(svg),
                       sha256=hashlib.sha256(svg).hexdigest(), dados=svg)
        db.add(m)
        db.commit()
        mid = m.id
    finally:
        db.close()
    r = client.get(f"/mapas/{mid}/arquivo?aluno={dono}")
    assert r.status_code == 200, (r.status_code, r.text[:200])
    assert r.content == svg
    assert r.headers.get("x-content-type-options") == "nosniff"
    assert "sandbox" in (r.headers.get("content-security-policy") or "")
    r = client.get(f"/mapas/{mid}/arquivo?aluno={outro}")
    assert r.status_code == 404, (r.status_code, r.text[:200])
    print("test_mapa_arquivo_so_do_dono_e_svg_com_sandbox OK")


# ------------------------------------------------------------ edital/mapear
def test_edital_mapear_exige_login_e_texto_curto_400():
    r = client.post("/edital/mapear", data={"texto": "curto"})
    assert r.status_code == 401, (r.status_code, r.text[:200])
    run = uuid.uuid4().hex[:8]
    r = client.post(
        "/auth/registrar",
        json={"email": f"s179-{run}@exemplo.com",
              "senha": "senha-de-teste-1", "nome": "Teste",
              "aceitou_termos": True},
        headers={"x-forwarded-for": "1.2.3.4, 9.9.7.1"})
    assert r.status_code == 200, (r.status_code, r.text[:300])
    token = r.json().get("token") or r.json().get("access_token")
    assert token, r.text[:300]
    auth = {"authorization": f"Bearer {token}"}
    r = client.post("/edital/mapear", data={"texto": "curto"}, headers=auth)
    assert r.status_code == 400, (r.status_code, r.text[:300])
    r = client.post(
        "/edital/mapear", headers=auth,
        files={"file": ("edital.exe", b"MZ" + b"\x00" * 100,
                        "application/octet-stream")},
        data={"texto": ""})
    assert r.status_code == 400, (r.status_code, r.text[:300])
    print("test_edital_mapear_exige_login_e_texto_curto_400 OK")


if __name__ == "__main__":
    test_agentes_sem_chave_ou_chave_errada_401()
    test_agentes_criar_claim_respond_ciclo_completo()
    test_preview_so_do_dono_e_recorta()
    test_mapa_arquivo_so_do_dono_e_svg_com_sandbox()
    test_edital_mapear_exige_login_e_texto_curto_400()
    print("S-179 OK 5/5")
