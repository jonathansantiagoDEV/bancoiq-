"""S-118 (M5) LGPD cobre MCP + S-119 (M18) aviso truncamento IA.

Dados falsos, banco temporário.
Roda: python tests/test_s118_s119_lote_m5_m18.py
"""
import os
import sys
import tempfile
import types
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s118-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.lgpd import router  # noqa: E402
from app.mcp_connector import McpAudit, McpKey  # noqa: E402
from app.models import User  # noqa: E402
from app.services import auth as auth_svc  # noqa: E402
from app.services import pipeline  # noqa: E402

Base.metadata.create_all(bind=engine)
# Tabelas MCP vivem no mcp_connector (Base próprio via models.Base?)
McpKey.__table__.create(bind=engine, checkfirst=True)
McpAudit.__table__.create(bind=engine, checkfirst=True)
app = FastAPI()
app.include_router(router)
client = TestClient(app)

db = SessionLocal()
ana = User(email="ana@exemplo.com", name="Ana",
           password_hash=auth_svc.hash_senha("senha-da-ana"))
bia = User(email="bia@exemplo.com", name="Bia",
           password_hash=auth_svc.hash_senha("senha-da-bia"))
db.add_all([ana, bia])
db.commit()
for u in (ana, bia):
    db.refresh(u)
db.add_all([
    McpKey(user_id=ana.id, nome="IA da Ana", prefixo="edtz_ana",
           salt="sal-ana", key_hash="hash-ana"),
    McpKey(user_id=bia.id, nome="IA da Bia", prefixo="edtz_bia",
           salt="sal-bia", key_hash="hash-bia"),
    McpAudit(key_id=1, user_id=ana.id, ferramenta="resumo",
             resultado="ok", ip="203.0.113.9"),
    McpAudit(key_id=2, user_id=bia.id, ferramenta="resumo",
             resultado="ok", ip="203.0.113.10"),
])
db.commit()
token_ana, _ = auth_svc.criar_sessao(db, ana)
bia_id = bia.id
db.close()
H = {"Authorization": f"Bearer {token_ana}"}

# S-118 exportação: metadados MCP da Ana, sem salt/hash, sem Bia.
r = client.get("/auth/meus-dados", headers=H)
assert r.status_code == 200, r.text
corpo = r.json()
chaves = corpo["dados"].get("chaves_mcp")
assert chaves and chaves[0]["prefixo"] == "edtz_ana", corpo["dados"].keys()
assert "salt" not in r.text and "key_hash" not in r.text
assert "hash-ana" not in r.text and "edtz_bia" not in r.text
aud = corpo["dados"].get("auditoria_mcp")
assert aud and aud[0]["ip"] == "203.0.113.9", aud
assert corpo["contagens"]["chaves_mcp"] == 1

# S-118 exclusão: MCP da Ana some, o da Bia fica.
r = client.post("/auth/minha-conta/excluir",
                json={"confirmacao": "EXCLUIR", "senha": "senha-da-ana"},
                headers=H)
assert r.status_code == 200, r.text
db = SessionLocal()
assert db.query(McpKey).filter_by(user_id=bia_id).count() == 1
assert db.query(McpKey).count() == 1
assert db.query(McpAudit).count() == 1
assert db.query(McpAudit).first().user_id == bia_id
db.close()

# S-119: PDF escaneado >60 páginas lido por IA avisa o corte.
pdf = Path(_tmp) / "prova.pdf"
pdf.write_bytes(b"%PDF-fake")
fechou = {"ok": False}


class _Doc:
    def __len__(self):
        return 100

    def __enter__(self):
        return self

    def __exit__(self, *a):
        fechou["ok"] = True


sys.modules["fitz"] = types.SimpleNamespace(open=lambda p: _Doc())
pipeline.pdf_layout.looks_like_layout_pdf = lambda p: False
pipeline.settings.ai_mode = "always"
pipeline.ai_extract.available = lambda: True
pipeline.ai_extract.provider = lambda: "gemini"
pipeline.ai_extract.extract_from_images = lambda imgs: {
    "found": 5, "with_answer": 5, "questions": []}
pipeline.scanned_pdf_pages = lambda p: list(range(100))
pipeline.pdf_page_images = lambda p, pages: [b"img"] * len(pages)
res, metodo, aviso = pipeline.extract_questions("", pdf, ".pdf")
assert metodo.startswith("IA"), metodo
assert "60" in aviso and "100" in aviso, aviso
assert fechou["ok"], "fitz.open sem fechar"

print("OK test_s118_s119_lote_m5_m18")
