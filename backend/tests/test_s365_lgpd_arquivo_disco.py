"""S-365: excluir a conta (LGPD) apagava a linha do arquivo importado
mas deixava o arquivo pessoal no disco (stored_path orfao).

O delete_import ja desvincula do disco quando nenhuma outra linha
usa o mesmo stored_path; a exclusao de conta nao fazia isso. Se
outra conta referencia o mesmo caminho, o arquivo fica.
"""
import os, sys, tempfile
from pathlib import Path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-b2-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["SEED_ACERVO"] = "false"; os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"
from fastapi.testclient import TestClient  # noqa: E402
from app import main as main_mod  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.models import SourceFile, User  # noqa: E402
from app.services import auth as auth_svc  # noqa: E402
client = TestClient(main_mod.app); db = SessionLocal()


def _conta(email, senha):
    u = User(email=email, password_hash=auth_svc.hash_senha(senha))
    db.add(u); db.commit(); db.refresh(u)
    tok, _ = auth_svc.criar_sessao(db, u)
    return u, {"authorization": f"Bearer {tok}"}


def _arquivo(dono, caminho):
    Path(caminho).parent.mkdir(parents=True, exist_ok=True)
    Path(caminho).write_bytes(b"documento pessoal b2")
    f = SourceFile(owner_id=dono, original_name="pessoal.pdf",
                   stored_path=str(caminho), mime_type="application/pdf",
                   sha256="b" * 64, extracted_text="texto pessoal")
    db.add(f); db.commit(); db.refresh(f)
    return f


def test_excluir_conta_remove_arquivo_do_disco():
    ana, h_ana = _conta("ana361b2@exemplo.com", "senha-da-ana")
    caminho = Path(_tmp) / "uploads" / "ana-pessoal.pdf"
    _arquivo(f"user:{ana.id}", caminho)
    r = client.post("/auth/minha-conta/excluir", headers=h_ana, json={
        "confirmacao": "EXCLUIR", "senha": "senha-da-ana"})
    assert r.status_code == 200, r.text
    assert not caminho.exists(), "arquivo pessoal ficou orfao no disco"


def test_caminho_compartilhado_com_outra_conta_fica():
    bia, h_bia = _conta("bia361b2@exemplo.com", "senha-da-bia")
    caio, _ = _conta("caio361b2@exemplo.com", "senha-do-caio")
    caminho = Path(_tmp) / "uploads" / "compartilhado.pdf"
    _arquivo(f"user:{bia.id}", caminho)
    _arquivo(f"user:{caio.id}", caminho)
    r = client.post("/auth/minha-conta/excluir", headers=h_bia, json={
        "confirmacao": "EXCLUIR", "senha": "senha-da-bia"})
    assert r.status_code == 200, r.text
    assert caminho.exists(), "apagou arquivo ainda referenciado por outra conta"
    db.expire_all()
    assert db.query(SourceFile).filter_by(
        owner_id=f"user:{caio.id}").count() == 1
