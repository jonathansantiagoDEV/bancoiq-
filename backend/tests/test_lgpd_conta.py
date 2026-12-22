"""Item 4 LGPD — exportar dados e excluir a própria conta.

Só dados falsos, banco temporário. Prova:
- sem login: 401 nos dois endpoints;
- exportação só traz a conta logada (sem hash de senha/token),
  nunca a base 'local-dev' nem outra conta;
- exclusão exige EXCLUIR + senha (ou e-mail, conta Google verificada);
- excluir apaga só o dono: base e outra conta ficam intactas,
  inclusive tentativa da outra conta em questão da base.
Roda: python tests/test_lgpd_conta.py
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-lgpd-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import event  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.lgpd import router  # noqa: E402
from app.models import (Attempt, Question, Simulado, SimuladoQuestao,  # noqa: E402
                        SourceFile, User)
from app.services import auth as auth_svc  # noqa: E402


@event.listens_for(engine, "connect")
def _fk_on(dbapi_conn, _rec):
    dbapi_conn.execute("PRAGMA foreign_keys=ON")


Base.metadata.create_all(bind=engine)
app = FastAPI()
app.include_router(router)
client = TestClient(app)

db = SessionLocal()
ana = User(email="ana@exemplo.com", name="Ana",
           password_hash=auth_svc.hash_senha("senha-da-ana"))
bia = User(email="bia@exemplo.com", name="Bia",
           password_hash=auth_svc.hash_senha("senha-da-bia"))
google = User(email="gabi@exemplo.com", name="Gabi",
              email_verificado=True,
              password_hash=auth_svc.hash_senha("desconhecida-aleatoria"))
db.add_all([ana, bia, google])
db.commit()
for u in (ana, bia, google):
    db.refresh(u)

q_base = Question(owner_id="local-dev", statement="Questão da base?")
q_ana = Question(owner_id=f"user:{ana.id}", statement="Questão da Ana?")
q_bia = Question(owner_id=f"user:{bia.id}", statement="Questão da Bia?")
arq_ana = SourceFile(owner_id=f"user:{ana.id}", original_name="ana.pdf",
                     stored_path="/tmp/ana.pdf", mime_type="application/pdf",
                     sha256="a" * 64, extracted_text="texto da Ana")
db.add_all([q_base, q_ana, q_bia, arq_ana])
db.commit()
for q in (q_base, q_ana, q_bia):
    db.refresh(q)
db.add_all([
    Attempt(owner_id=f"user:{ana.id}", question_id=q_base.id,
            selected_option="A", is_correct=True),
    Attempt(owner_id=f"user:{bia.id}", question_id=q_base.id,
            selected_option="B", is_correct=False),
])
sim = Simulado(owner_id=f"user:{ana.id}",
               prazo_em=datetime.utcnow() + timedelta(hours=3))
db.add(sim)
db.commit()
db.refresh(sim)
db.add(SimuladoQuestao(simulado_id=sim.id, question_id=q_base.id,
                       ordem=1, bloco="gerais", resposta="A"))
db.commit()
token_ana, _ = auth_svc.criar_sessao(db, ana)
token_bia, _ = auth_svc.criar_sessao(db, bia)
token_google, _ = auth_svc.criar_sessao(db, google)
bia_id = bia.id
db.close()

H_ANA = {"Authorization": f"Bearer {token_ana}"}
H_BIA = {"Authorization": f"Bearer {token_bia}"}
H_GOOGLE = {"Authorization": f"Bearer {token_google}"}

# Sem login: nada.
assert client.get("/auth/meus-dados").status_code == 401
assert client.post("/auth/minha-conta/excluir",
                   json={"confirmacao": "EXCLUIR"}).status_code == 401

# Exportação da Ana: só dela, sem segredo, com download.
r = client.get("/auth/meus-dados", headers=H_ANA)
assert r.status_code == 200, r.text
assert "attachment" in r.headers.get("content-disposition", "")
corpo = r.json()
assert corpo["conta"]["email"] == "ana@exemplo.com"
assert "password_hash" not in corpo["conta"]
assert "token_hash" not in r.text and "stored_path" not in r.text
enunciados = [q["statement"]
              for q in corpo["dados"]["questoes_pessoais"]]
assert enunciados == ["Questão da Ana?"], enunciados
assert corpo["contagens"]["tentativas"] == 1
assert corpo["contagens"]["simulados"] == 1
assert corpo["dados"]["simulados"][0]["questoes"][0]["resposta"] == "A"
assert "Questão da base?" not in r.text
assert "bia@exemplo.com" not in r.text

# Confirmação fraca / senha errada: nada apaga.
for payload in ({"confirmacao": "excluir", "senha": "senha-da-ana"},
                {"confirmacao": "EXCLUIR", "senha": "errada"},
                {"confirmacao": "EXCLUIR"},
                {"confirmacao": "EXCLUIR", "senha": "errada",
                 "email": "ana@exemplo.com"}):
    r = client.post("/auth/minha-conta/excluir", json=payload,
                    headers=H_ANA)
    assert r.status_code in (400, 401), (payload, r.status_code, r.text)
assert client.get("/auth/meus-dados", headers=H_ANA).status_code == 200

# Exclusão certa da Ana.
r = client.post("/auth/minha-conta/excluir",
                json={"confirmacao": "EXCLUIR", "senha": "senha-da-ana"},
                headers=H_ANA)
assert r.status_code == 200, r.text
assert r.json()["questoes_desvinculadas"] == 0
# Sessão dela morreu junto.
assert client.get("/auth/meus-dados", headers=H_ANA).status_code == 401

db = SessionLocal()
assert db.query(User).filter_by(email="ana@exemplo.com").first() is None
assert db.query(User).filter_by(email="bia@exemplo.com").first() is not None
donos_q = {q.owner_id for q in db.query(Question).all()}
assert donos_q == {"local-dev", f"user:{bia_id}"}, donos_q
assert db.query(Attempt).filter_by(
    owner_id=f"user:{bia_id}").count() == 1  # tentativa da Bia na base
assert db.query(Attempt).count() == 1
assert db.query(Simulado).count() == 0
assert db.query(SourceFile).count() == 0
db.close()

# Conta Google verificada: EXCLUIR + e-mail (sem senha conhecida).
r = client.post("/auth/minha-conta/excluir",
                json={"confirmacao": "EXCLUIR",
                      "email": "gabi@exemplo.com"}, headers=H_GOOGLE)
assert r.status_code == 200, r.text
# Bia continua de pé e exportando só o dela.
r = client.get("/auth/meus-dados", headers=H_BIA)
assert r.status_code == 200
assert [q["statement"] for q in r.json()["dados"]["questoes_pessoais"]] \
    == ["Questão da Bia?"]

print("OK test_lgpd_conta")
