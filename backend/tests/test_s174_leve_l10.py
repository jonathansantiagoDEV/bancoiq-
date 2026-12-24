"""S-174 leve L10 (auditoria 2026-12-23): cache velho apos escrita.

O indice de busca ficava guardado por 3 min sem invalidacao: questao
importada/apagada ou destaque novo nao aparecia (nem sumia) ate o TTL
vencer, e as leis truncavam em 8.000 paragrafos sem aviso. Correcao:
impressao digital barata (contagens/maximos) conferida a cada leitura
— mudou, remonta na hora; sem mudanca, cache continua valendo — e
campo aditivo leis_truncadas avisando o corte.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s174-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.database import Base  # noqa: E402
from app.models import Question  # noqa: E402
from app.services import cockpit  # noqa: E402

DONO = "aluno:testes174"


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def _questao(db, enunciado):
    q = Question(owner_id=DONO, subject="Direito Constitucional",
                 topic="Direitos fundamentais", statement=enunciado,
                 option_a="a", option_b="b", correct_option="A")
    db.add(q)
    db.commit()
    return q


def test_indice_reflete_escrita_sem_esperar_ttl():
    db = _db()
    cockpit._INDICE_CACHE.clear()
    _questao(db, "Primeira questao do indice?")
    d1 = cockpit.indice_busca(db, DONO)
    assert [q["trecho"] for q in d1["questoes"]] == [
        "Primeira questao do indice?"]
    assert d1["leis_truncadas"] is False
    # sem escrita, o cache continua valendo (mesmo objeto)
    assert cockpit.indice_busca(db, DONO) is d1
    # escrita nova: indice remonta na hora, sem esperar os 3 min
    _questao(db, "Segunda questao importada depois?")
    d2 = cockpit.indice_busca(db, DONO)
    assert d2 is not d1
    assert len(d2["questoes"]) == 2, d2["questoes"]
    # apagar tambem reflete na hora
    db.query(Question).filter(
        Question.statement.like("Primeira%")).delete()
    db.commit()
    d3 = cockpit.indice_busca(db, DONO)
    assert [q["trecho"] for q in d3["questoes"]] == [
        "Segunda questao importada depois?"]
