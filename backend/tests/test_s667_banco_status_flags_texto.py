"""S-667: needs_review/arquivada legados em texto nas contagens
do banco.status: 'true'/'sim'/'1' nao casavam o isnot(True) e
questao em curadoria/arquivada inflava questoes_pessoais,
questoes_base e o total deduplicado da tela do banco.
S-653 saneou a base_ativada; as contagens do status ficaram.

So afirmativa explicita (true/1/sim pelo CAST) exclui da
contagem; negativa em texto segue contando, sem apagar linha.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s667-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import BancoUsuario, Base, Question  # noqa: E402
from app.services import banco  # noqa: E402

DONO = "user:667"


def _questao(db, dono, enunciado):
    q = Question(owner_id=dono, subject="Direito Constitucional",
                 topic="Art. 5", statement=enunciado,
                 option_a="A", option_b="B", option_c="C",
                 option_d="D", option_e="E", correct_option="A",
                 answer_verified=True, needs_review=False,
                 arquivada=False)
    db.add(q)
    db.flush()
    return q.id


def test_status_fora_curadoria_arquivada_texto():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    db.add(BancoUsuario(owner_id=DONO, base_ativada=True))
    pessoal_curadoria = _questao(db, DONO, "Pessoal em curadoria?")
    pessoal_arquivada = _questao(db, DONO, "Pessoal arquivada?")
    pessoal_boa = _questao(db, DONO, "Boa repetida?")
    base_curadoria = _questao(db, banco.OWNER_BASE, "Base curadoria?")
    base_boa_dup = _questao(db, banco.OWNER_BASE, "Boa repetida?")
    base_boa = _questao(db, banco.OWNER_BASE, "Base boa unica?")
    db.commit()
    with engine.begin() as conn:
        conn.execute(text("UPDATE questions SET needs_review='true'"
                          " WHERE id=:i"), {"i": pessoal_curadoria})
        conn.execute(text("UPDATE questions SET arquivada='sim'"
                          " WHERE id=:i"), {"i": pessoal_arquivada})
        conn.execute(text("UPDATE questions SET needs_review='false',"
                          " arquivada='false' WHERE id IN (:a,:b,:c)"),
                     {"a": pessoal_boa, "b": base_boa_dup,
                      "c": base_boa})
        conn.execute(text("UPDATE questions SET needs_review='1'"
                          " WHERE id=:i"), {"i": base_curadoria})
    db.expire_all()
    status = banco.status(db, DONO)
    assert status["base_ativada"] is True, status
    assert status["questoes_pessoais"] == 1, status
    assert status["questoes_base"] == 2, status
    # copia pessoal + copia da base da mesma questao = uma no total
    assert status["total"] == 2, status


if __name__ == "__main__":
    test_status_fora_curadoria_arquivada_texto()
    print("S-667 OK")
