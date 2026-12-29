"""S-422: destaque com scope q:001:enunciado (zero a esquerda,
aceito no sync) ou q:1 (sem sufixo) nao era reconhecido como
referencia a questao: apagar o import (S-245) ou excluir a conta
(LGPD S-304) apagava a questao e deixava o destaque alheio orfao,
em vez de arquivar/desvincular preservando o historico."""
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="editalize-s422-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/s422.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["BANCOIQ_KEEPALIVE"] = "0"
os.environ["UPLOAD_DIR"] = f"{_tmp}/up"
os.environ.pop("ADMIN_EMAILS", None)

from fastapi.testclient import TestClient  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import DestaqueTexto, Question, SourceFile, User  # noqa: E402
from app.services import auth as auth_svc  # noqa: E402

c = TestClient(app, raise_server_exceptions=False)


def _questao(db, owner, statement, source_file_id=None):
    q = Question(owner_id=owner, source_file_id=source_file_id,
                 subject="Direito Constitucional", topic="Teste",
                 statement=statement, option_a="alfa", option_b="beta",
                 option_c="gama", option_d="delta", option_e="epsilon",
                 correct_option="A", answer_verified=True,
                 needs_review=False, review_reasons="")
    db.add(q)
    db.flush()
    return q


def test_apagar_import_preserva_scope_zero_esquerda_e_sem_sufixo():
    _SUF = uuid.uuid4().hex[:8]  # bootstrap roda guard + test_*
    dono = f"aluno:s422dono{_SUF}"
    with SessionLocal() as db:
        arq = SourceFile(owner_id=dono, original_name="prova.pdf",
                         stored_path=f"{_tmp}/prova.pdf",
                         mime_type="application/pdf", sha256=(_SUF * 8)[:64],
                         extracted_text="texto")
        db.add(arq)
        db.flush()
        q1 = _questao(db, dono, "Questao um do S-422?", arq.id)
        q2 = _questao(db, dono, "Questao dois do S-422?", arq.id)
        db.add(DestaqueTexto(owner_id=f"aluno:s422outra{_SUF}", client_id=f"d1-{_SUF}",
                             scope=f"q:00{q1.id}:enunciado",
                             texto="trecho"))
        db.add(DestaqueTexto(owner_id=f"aluno:s422outra{_SUF}", client_id=f"d2-{_SUF}",
                             scope=f"q:{q2.id}", texto="trecho"))
        db.commit()
        arq_id, ids = arq.id, (q1.id, q2.id)
    r = c.delete(f"/imports/{arq_id}?aluno=s422dono{_SUF}")
    assert r.status_code == 200, r.text
    assert r.json()["archived_questions"] == 2, r.text
    with SessionLocal() as db:
        for qid in ids:
            q = db.get(Question, qid)
            assert q is not None and q.arquivada, (qid, q)
        assert db.query(DestaqueTexto).filter_by(
            owner_id=f"aluno:s422outra{_SUF}").count() == 2


def test_lgpd_desvincula_scope_zero_esquerda():
    _SUF = uuid.uuid4().hex[:8]
    with SessionLocal() as db:
        user = User(email=f"s422-{_SUF}@teste.local", name="Teste",
                    password_hash=auth_svc.hash_senha("senha-teste-422"),
                    senha_definida=True)
        db.add(user)
        db.flush()
        q = _questao(db, f"user:{user.id}", "Questao pessoal S-422?")
        db.add(DestaqueTexto(owner_id=f"aluno:s422outra{_SUF}", client_id=f"d3-{_SUF}",
                             scope=f"q:00{q.id}:enunciado",
                             texto="trecho"))
        db.commit()
        token, _ = auth_svc.criar_sessao(db, user)
        qid = q.id
    r = c.post("/auth/minha-conta/excluir",
               headers={"Authorization": f"Bearer {token}"},
               json={"confirmacao": "EXCLUIR",
                     "senha": "senha-teste-422"})
    assert r.status_code == 200, r.text
    assert r.json()["questoes_desvinculadas"] == 1, r.text
    with SessionLocal() as db:
        q = db.get(Question, qid)
        assert q is not None and q.owner_id == "conta-excluida", q


if __name__ == "__main__":
    test_apagar_import_preserva_scope_zero_esquerda_e_sem_sufixo()
    test_lgpd_desvincula_scope_zero_esquerda()
    print("S-422 OK")
