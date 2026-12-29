"""S-522: questao legada com campo nao-texto (statement em BLOB,
correct_option inteiro) derrubava o simulado inteiro: separar_
contexto passava o statement cru para o regex (TypeError com
bytes), _gabarito_respondivel fazia .strip() cru (AttributeError
com int) e a disciplina efetiva passava subject/topic crus para a
canonizacao. O pacote offline ja trata isso (S-510); o simulado
ficou de fora — uma linha suja = nenhum simulado.

Enunciado/gabarito nao-texto = questao nao respondivel (fora da
montagem, contada em excluidas_invalidas); campo de apoio sujo
degrada so ele, sem esconder a boa.
"""
import os
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s522-")
os.environ.setdefault("DATABASE_URL", "sqlite:///" + _tmp + "/t.db")
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import Base, Question  # noqa: E402
from app.services import simulado as sim  # noqa: E402


def _questao(db, enunciado):
    q = Question(owner_id="user:522", subject="Direito Constitucional",
                 topic="Art. 5", statement=enunciado, option_a="A",
                 option_b="B", option_c="C", option_d="D",
                 option_e="E", correct_option="A", nivel="medio",
                 answer_verified=True)
    db.add(q)
    db.commit()
    return q.id


def test_simulado_campo_nao_texto_nao_derruba():
    assert sim.separar_contexto(b"\x00\xff") == ("", "", False)
    assert sim._gabarito_respondivel(SimpleNamespace(
        statement="Enunciado?", correct_option=1, option_a="A")) is None
    assert sim._questao_respondivel(SimpleNamespace(
        statement=b"\x00\xff", correct_option="A",
        option_a="A")) is False

    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    boa = _questao(db, "Enunciado bom?")
    suja = _questao(db, "Enunciado que vira blob?")
    apoio_sujo = _questao(db, "Enunciado com apoio sujo?")
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE questions SET statement = x'00ff',"
            " option_a = x'00ff' WHERE id = :i"), {"i": suja})
        conn.execute(text(
            "UPDATE questions SET exam_board = x'00ff',"
            " year = 'abc', explanation = x'00ff' WHERE id = :i"),
            {"i": apoio_sujo})
    db.expire_all()
    escolhidas, composicao = sim.montar(db, "user:522", "user:522")
    ids = [q.id for q, _bloco in escolhidas]
    assert boa in ids and apoio_sujo in ids, ids
    assert suja not in ids, ids
    assert composicao["excluidas_invalidas"] == 1, composicao
    # questao de apoio sujo ja dentro de um simulado legado nao
    # derruba a leitura nem vaza bytes p/ a tela
    q_apoio = db.query(Question).filter_by(id=apoio_sujo).first()
    item = SimpleNamespace(ordem=1, bloco="especificos", peso=2,
                           resposta=None, marcada_revisar=False,
                           acertou=None)
    out = sim._questao_out(item, q_apoio, revelar=True)
    assert out["exam_board"] == "" and out["year"] is None, out
    assert out["explanation"] == "", out
    assert out["statement"] == "Enunciado com apoio sujo?", out


if __name__ == "__main__":
    test_simulado_campo_nao_texto_nao_derruba()
    print("S-522 OK")
