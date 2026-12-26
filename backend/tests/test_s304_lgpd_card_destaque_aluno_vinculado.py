"""S-304: LGPD exclusao — card/destaque de outra conta e aluno
vinculado herdavel. Questao pessoal referenciada so por card de
erro (ref fraca) / destaque (scope q:<id>:) de outra conta era
apagada deixando os dois orfaos (S-245 ja tratava no apagar
import); dado sob aluno:<id> vinculado nao era exportado nem
apagado, e sem o LocalClaim a proxima conta herdava o aparelho."""
import os, sys, tempfile
from datetime import datetime, timedelta
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s304-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"; os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"
from fastapi.testclient import TestClient  # noqa: E402
from app import main as main_mod  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.models import (Attempt, DestaqueTexto, ItemRevisao,  # noqa: E402
                        LocalClaim, Question, User)
from app.services import auth as auth_svc  # noqa: E402
client = TestClient(main_mod.app); db = SessionLocal()

def _conta(email, senha):
    u = User(email=email, password_hash=auth_svc.hash_senha(senha))
    db.add(u); db.commit(); db.refresh(u)
    tok, _ = auth_svc.criar_sessao(db, u)
    return u, {"authorization": f"Bearer {tok}"}

def test_card_destaque_alheio_desvincula_questao():
    ana, h_ana = _conta("ana304@exemplo.com", "senha-da-ana")
    bia, _ = _conta("bia304@exemplo.com", "senha-da-bia")
    q = Question(owner_id=f"user:{ana.id}", statement="Pessoal da Ana")
    db.add(q); db.commit(); db.refresh(q)
    db.add_all([
        ItemRevisao(owner_id=f"user:{bia.id}", tipo="erro", ref=str(q.id),
                    titulo="Pessoal da Ana",
                    vencimento=datetime.utcnow() + timedelta(days=1)),
        DestaqueTexto(owner_id=f"user:{bia.id}", client_id="d304",
                      scope=f"q:{q.id}:enunciado", texto="Pessoal",
                      inicio=0, fim=5)])
    db.commit(); qid = q.id
    r = client.post("/auth/minha-conta/excluir", headers=h_ana, json={
        "confirmacao": "EXCLUIR", "senha": "senha-da-ana"})
    assert r.status_code == 200, r.text
    assert r.json()["questoes_desvinculadas"] == 1, r.json()
    db.expire_all()
    assert db.get(Question, qid).owner_id == "conta-excluida"
    assert db.query(ItemRevisao).filter_by(
        owner_id=f"user:{bia.id}").count() == 1  # dado alheio intacto
    assert db.query(DestaqueTexto).filter_by(
        owner_id=f"user:{bia.id}").count() == 1

def test_aluno_vinculado_exporta_apaga_e_nao_herda():
    carla, h_carla = _conta("carla304@exemplo.com", "senha-da-carla")
    bia, h_bia = _conta("bia304b@exemplo.com", "senha-da-bia")
    local = "aluno:aparelho304"
    q_base = Question(owner_id="local-dev", statement="Base")
    db.add(q_base); db.commit(); db.refresh(q_base)
    db.add_all([LocalClaim(local_id=local, user_id=carla.id),
                Attempt(owner_id=local, question_id=q_base.id,
                        selected_option="B", is_correct=False),
                Question(owner_id=local, statement="Visitante da Carla")])
    db.commit()
    r = client.get("/auth/meus-dados", headers=h_carla)
    assert r.status_code == 200 and "Visitante da Carla" in r.text, r.text[:300]
    assert client.post("/auth/reivindicar", headers=h_bia,
                       json={"aluno": "aparelho304"}).status_code == 409
    r = client.post("/auth/minha-conta/excluir", headers=h_carla, json={
        "confirmacao": "EXCLUIR", "senha": "senha-da-carla"})
    assert r.status_code == 200, r.text
    db.expire_all()
    assert db.query(Attempt).filter_by(owner_id=local).count() == 0
    assert db.query(Question).filter_by(owner_id=local).count() == 0
    r = client.post("/auth/reivindicar", headers=h_bia,
                    json={"aluno": "aparelho304"})
    assert r.status_code == 200 and r.json()["movidas"] == 0, r.text
    assert db.query(Question).filter_by(
        owner_id=f"user:{bia.id}").count() == 0
