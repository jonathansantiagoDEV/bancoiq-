"""S-616: arquivo importado legado fora de tipo derrubava a lista
de importacoes: SourceOut nao tinha os validadores que QuestionOut
(S-592)/MapaOut (S-583)/UsuarioOut (S-511) ja ganharam — BLOB
invalido em original_name/banca/orgao, ano em texto lixo/NaN e
prova_oficial fora de 0/1 (2) viravam ValidationError, e o
bool() cru do main lia prova_oficial "false" como oficial.
created_at em texto lixo estourava ja na query (processador
DateTime) e status gravado com caixa/espaco (" Completed ")
sumia do enum e saia vazio. S-487 cobriu status NULL/fora do
enum — o resto da linha ficou.

Nao-texto degrada so o campo (vazio), ano em texto numerico vale
como numero e lixo vale None, prova_oficial so afirmativo
explicito, data ilegivel vale vazia e status normaliza
caixa/espaco, sem esconder o arquivo da lista.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s616-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app import main  # noqa: E402
from app.models import Base, SourceFile  # noqa: E402
from app.schemas import SourceOut  # noqa: E402

DONO = "user:616"


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    sujo = SourceFile(owner_id=DONO, original_name="prova.pdf",
                      stored_path="x", mime_type="application/pdf",
                      sha256="a" * 64, extracted_text="abc")
    bom = SourceFile(owner_id=DONO, original_name="boa.pdf",
                     stored_path="y", mime_type="application/pdf",
                     sha256="b" * 64, extracted_text="abcd",
                     banca="FCC", ano=2024, orgao="DPE",
                     cargo="Tecnico", nivel="medio",
                     fonte="oficial_fcc", prova_oficial=True)
    db.add_all([sujo, bom])
    db.commit()
    sujo_id, bom_id = sujo.id, bom.id
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE source_files SET original_name = :blob,"
            " banca = :blob, orgao = :blob, ano = 'lixo',"
            " prova_oficial = 'false', status = ' Completed ',"
            " created_at = 'lixo' WHERE id = :i"),
            {"blob": b"\xff\xfe", "i": sujo_id})
    db.expire_all()
    return db, sujo_id, bom_id


def test_sourceout_legado_degrada_so_o_campo():
    base = dict(id=1, original_name="a.pdf", status="completed",
                extracted_characters=10, questions=2,
                created_at="2026-01-01T00:00:00")
    sujo = SourceOut(**{**base, "original_name": b"\xff\xfe",
                        "banca": b"\xff", "orgao": None,
                        "ano": "lixo", "prova_oficial": 2})
    assert sujo.original_name == "" and sujo.banca == ""
    assert sujo.orgao == "" and sujo.ano is None
    assert sujo.prova_oficial is False
    assert SourceOut(**{**base, "ano": float("nan")}).ano is None
    assert SourceOut(**{**base, "ano": "2024"}).ano == 2024
    assert SourceOut(**{**base,
                        "prova_oficial": "false"}).prova_oficial is False
    assert SourceOut(**{**base,
                        "prova_oficial": "true"}).prova_oficial is True


def test_lista_importacoes_linha_suja_nao_derruba():
    db, sujo_id, bom_id = _db()
    lista = main.list_imports(None, aluno=DONO, db=db)
    json.dumps([x.model_dump() for x in lista], allow_nan=False)
    por_id = {x.id: x for x in lista}
    sujo = por_id[sujo_id]
    assert sujo.original_name == "" and sujo.banca == ""
    assert sujo.orgao == "" and sujo.ano is None
    assert sujo.prova_oficial is False, sujo
    assert sujo.status == "completed", sujo
    assert sujo.created_at == "", sujo
    assert sujo.extracted_characters == 3
    bom = por_id[bom_id]
    assert bom.original_name == "boa.pdf" and bom.ano == 2024
    assert bom.prova_oficial is True and bom.banca == "FCC"
    assert bom.created_at, bom


if __name__ == "__main__":
    test_sourceout_legado_degrada_so_o_campo()
    test_lista_importacoes_linha_suja_nao_derruba()
    print("S-616 OK")
