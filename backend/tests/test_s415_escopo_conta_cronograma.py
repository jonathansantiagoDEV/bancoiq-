"""S-415 cobranca MENGAO ciclo 36: escopo por conta no backend.

Cronograma pessoal (preset DPE-PB auto pre-21/12) so na conta
principal; outra conta antiga sem concurso nao nasce com preset nem
grava preset via preferencias. Preset ja salvo continua preservado.
PUT/GET /cronograma e /estado sempre pelo user_id do token: teste
com duas contas, nada de uma aparece nem sobe na outra, sem apagar
dados. Flag cronograma_pessoal no servidor (/auth/eu e /cronograma).
SQLite temporario, contas falsas. Roda:
python tests/test_s415_escopo_conta_cronograma.py
"""
import json
import os
import sys
import tempfile
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="editalize-s415-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["BANCOIQ_KEEPALIVE"] = "0"
os.environ["UPLOAD_DIR"] = f"{_tmp}/up"
os.environ.pop("ADMIN_EMAILS", None)

from fastapi.testclient import TestClient  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402
from app.services import auth as auth_svc, cockpit  # noqa: E402

ANTIGA = datetime(2026, 12, 19, 12, 0)  # pre-21/12: auto-preset legado


def _user(db, email, concurso=None):
    u = User(email=email, name="Teste", password_hash="x",
             created_at=ANTIGA,
             concurso_json=json.dumps(concurso) if concurso else "")
    db.add(u); db.commit(); db.refresh(u)
    token, _ = auth_svc.criar_sessao(db, u)
    return u, {"Authorization": f"Bearer {token}"}


with SessionLocal() as db:
    principal, h_principal = _user(db, "principal@teste.local")
    outra, h_outra = _user(db, "outra@teste.local")
    salva, h_salva = _user(db, "salva@teste.local",
                           {"nome": "DPE-PB", "preset": "dpe-pb",
                            "materias": ["Portugues"]})
    # auto-preset legado: so a principal; preset salvo preservado
    assert cockpit.preset_efetivo(db, f"user:{principal.id}") == "dpe-pb"
    assert cockpit.preset_efetivo(db, f"user:{outra.id}") == "", \
        "conta antiga nao-principal nasceu com preset pessoal"
    assert cockpit.preset_efetivo(db, f"user:{salva.id}") == "dpe-pb"

c = TestClient(app)
# flag no servidor
r = c.get("/auth/eu", headers=h_principal)
assert r.status_code == 200 and r.json().get("cronograma_pessoal") is True, r.text
r = c.get("/auth/eu", headers=h_outra)
assert r.status_code == 200 and r.json().get("cronograma_pessoal") is False, r.text

# cronograma: token manda, aluno/visitante nao
r = c.put("/cronograma", headers=h_principal,
          json={"datas": ["2026-12-14"]})
assert r.status_code == 200 and r.json()["datas"] == ["2026-12-14"], r.text
assert r.json().get("cronograma_pessoal") is True, r.text
r = c.get("/cronograma?aluno=visitante123", headers=h_outra)
assert r.status_code == 200 and r.json()["datas"] == [], r.text
assert r.json().get("cronograma_pessoal") is False, r.text
assert c.get("/cronograma").status_code == 401
assert c.put("/cronograma", json={"datas": ["2026-12-15"]}).status_code == 401
r = c.get("/cronograma", headers=h_principal)
assert r.json()["datas"] == ["2026-12-14"], r.text  # nada apagado/subido

# estado: isolado por conta
r = c.put("/estado", headers=h_outra, json={"itens": {
    "bancoiq_mural": {"valor": ["da outra"], "atualizadoEm": 1000}}})
assert r.status_code == 200, r.text
r = c.get("/estado", headers=h_principal)
assert "bancoiq_mural" not in r.json()["itens"], r.text
r = c.get("/estado", headers=h_outra)
assert r.json()["itens"]["bancoiq_mural"]["valor"] == ["da outra"], r.text
assert c.get("/estado").status_code == 401

# preferencias: outra antiga nao grava preset; principal e salva sim
concurso = {"nome": "DPE-PB", "preset": "dpe-pb", "materias": ["Portugues"]}
r = c.put("/auth/preferencias", headers=h_outra, json={"concurso": concurso})
assert r.status_code == 400, r.text
r = c.put("/auth/preferencias", headers=h_salva, json={"concurso": concurso})
assert r.status_code == 200, r.text
r = c.put("/auth/preferencias", headers=h_principal,
          json={"concurso": concurso})
assert r.status_code == 200, r.text
assert r.json().get("cronograma_pessoal") is True, r.text

print("test_s415_escopo_conta_cronograma: OK")
