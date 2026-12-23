"""Lote S-107/S-108 (M-025: faceta Provas divergente).

S-107: GET /provas/catalogo contava questoes_no_acervo incluindo
  needs_review (por_arquivo e por_orgao), enquanto facetas/lista/
  stats excluem — mesma prova contava mais em Provas que em
  Questoes (346/308 da auditoria). E `por_arquivo or por_orgao`
  subcontava quando a importacao parcial por arquivo era menor
  que a contagem por orgao/cargo/ano.
S-108: _prova_no_acervo (selo ja no acervo) tinha o mesmo defeito
  nas duas consultas e o mesmo retorno antecipado por nome.
Correcao: needs_review fora das contagens e max(arquivo, orgao),
  mesma regra das demais telas, para todo site/conta.
"""
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s107-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Question, SourceFile  # noqa: E402

client = TestClient(app, raise_server_exceptions=False)

# Primeira prova do catalogo oficial (fcc-2023-trt18-tecnico-medio).
PROVA = {
    "arquivo_preparado": "fcc-2023-trt18-tecnico-medio.pdf",
    "orgao": "TRT18 (GO)",
    "cargo": "Técnico Judiciário - Área Administrativa",
    "ano": 2023,
}


def _semear(dono):
    """2 validas pelo arquivo + 1 needs_review pelo arquivo +
    5 validas oficiais etiquetadas orgao/cargo/ano (sem arquivo).
    Contagem certa (regra das demais telas): max(2, 5) = 5.
    Antes: por_arquivo = 3 (com needs_review) e o `or` parava ai."""
    db = SessionLocal()
    try:
        arq = SourceFile(owner_id=dono, original_name=PROVA["arquivo_preparado"],
                         stored_path="x", mime_type="application/pdf",
                         sha256=uuid.uuid4().hex)
        db.add(arq)
        db.flush()
        for i in range(2):
            db.add(Question(owner_id=dono, source_file_id=arq.id,
                            statement=f"valida arquivo {i}"))
        db.add(Question(owner_id=dono, source_file_id=arq.id,
                        statement="em curadoria", needs_review=True))
        for i in range(5):
            db.add(Question(owner_id=dono, statement=f"oficial {i}",
                            fonte="oficial_fcc", orgao=PROVA["orgao"],
                            cargo=PROVA["cargo"], year=PROVA["ano"]))
        # needs_review etiquetada tambem nao pode inflar por_orgao.
        db.add(Question(owner_id=dono, statement="oficial em curadoria",
                        fonte="oficial_fcc", orgao=PROVA["orgao"],
                        cargo=PROVA["cargo"], year=PROVA["ano"],
                        needs_review=True))
        db.commit()
    finally:
        db.close()


def test_s107_catalogo_conta_como_as_demais_telas():
    aparelho = f"s107-{uuid.uuid4().hex[:8]}"
    _semear(f"aluno:{aparelho}")
    r = client.get(f"/provas/catalogo?aluno={aparelho}",
                   headers={"x-forwarded-for": "1.2.3.4, 9.9.9.107"})
    assert r.status_code == 200, (r.status_code, r.text)
    prova = next(p for p in r.json()["provas"]
                 if p["id"] == "fcc-2023-trt18-tecnico-medio")
    assert prova["questoes_no_acervo"] == 5, prova
    assert prova["ja_no_acervo"] is True


def test_s108_prova_no_acervo_mesma_regra():
    dono = f"aluno:s108-{uuid.uuid4().hex[:8]}"
    _semear(dono)
    db = SessionLocal()
    try:
        assert main._prova_no_acervo(db, PROVA, dono) == 5
    finally:
        db.close()
