"""S-510: questao legada com campo nao-texto (statement/option_a/
subject em BLOB, year em texto) derrubava o pacote offline
inteiro com AttributeError/TypeError: _gabarito_respondivel fazia
.strip() cru e o filtro de disciplina passava o subject cru para
a canonizacao. Uma linha suja = nenhum pacote para o aparelho.

Enunciado/alternativa nao-texto = questao nao respondivel (fora
do pacote, contada em excluidas_invalidas); campo de apoio sujo
(subject/year/explanation) degrada so ele, sem esconder a boa.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s510-")
os.environ.setdefault("DATABASE_URL", "sqlite:///" + _tmp + "/x.db")
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, Question  # noqa: E402
from app.services import offline  # noqa: E402


def _questao(db, enunciado):
    q = Question(owner_id="user:7", subject="Direito Constitucional",
                 topic="Art. 5", statement=enunciado, option_a="A",
                 option_b="B", option_c="C", option_d="D",
                 option_e="E", correct_option="A", nivel="medio",
                 answer_verified=True)
    db.add(q)
    db.commit()
    return q.id


def test_pacote_offline_campo_nao_texto_nao_derruba():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    boa = _questao(db, "Enunciado bom?")
    apoio_sujo = _questao(db, "Enunciado com apoio sujo?")
    suja = _questao(db, "Enunciado que vira blob?")
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE questions SET subject = x'00ff', year = 'abc',"
            " explanation = x'00ff' WHERE id = :i"), {"i": apoio_sujo})
        conn.execute(text(
            "UPDATE questions SET statement = x'00ff',"
            " option_a = x'00ff' WHERE id = :i"), {"i": suja})
    db.expire_all()
    pacote = offline.montar_pacote(db, "user:7")
    ids = [q["id"] for q in pacote["questoes"]]
    assert ids == [boa, apoio_sujo], pacote
    assert pacote["excluidas_invalidas"] == 1, pacote
    degradada = pacote["questoes"][1]
    assert degradada["subject"] == "A classificar", degradada
    assert degradada["year"] is None, degradada
    assert degradada["explanation"] == "", degradada
    assert pacote["questoes"][0]["statement"] == "Enunciado bom?"


if __name__ == "__main__":
    test_pacote_offline_campo_nao_texto_nao_derruba()
    print("S-510 OK")
