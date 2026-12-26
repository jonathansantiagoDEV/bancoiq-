"""S-268: arquivo chamado so "gabarito.pdf" nao era gabarito.

key_base exigia base nomeada ("prova_gabarito"/"gabarito_prova"):
"gabarito.pdf"/"respostas.pdf" voltavam None e o arquivo era lido
como arquivo de questoes; "gabarito_oficial.pdf" pareava com uma
base chamada "oficial". Nome pelado e gabarito sem base nomeada:
guarda sem inventar pareamento e avisa como renomear p/ aplicar.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s268-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"

from app import main as main_mod  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.models import ImportStatus, SourceFile  # noqa: E402
from app.services import answer_key  # noqa: E402


def test_nome_pelado_e_gabarito_sem_base():
    for nome in ("gabarito.pdf", "respostas.pdf", "Gabarito Oficial.pdf",
                 "gabarito-definitivo.pdf", "resposta.pdf"):
        assert answer_key.key_base(nome) == "", nome


def test_nome_com_base_e_prova_seguem_iguais():
    assert answer_key.key_base("prova_gabarito.pdf") == "prova"
    assert answer_key.key_base("gabarito_prova.pdf") == "prova"
    assert answer_key.key_base("prova.pdf") is None
    assert answer_key.key_base("questoes.pdf") is None


def test_build_questions_guarda_pelado_sem_criar_questao():
    db = SessionLocal()
    rec = SourceFile(owner_id="s268", original_name="gabarito.pdf",
                     stored_path=f"{_tmp}/gabarito.pdf",
                     mime_type="application/pdf", sha256="a" * 64,
                     extracted_text="1-B 2-C 3-A 4-E 5-D")
    db.add(rec)
    db.commit()
    out = main_mod.build_questions(db, rec, permitir_ia=False)
    assert out["found"] == 0 and out["key_size"] == 5, out
    assert "renomeie" in out["message"].lower(), out["message"]
    db.refresh(rec)
    assert rec.status == ImportStatus.completed
    db.close()
