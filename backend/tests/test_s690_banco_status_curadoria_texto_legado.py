"""S-690: needs_review/arquivada legadas em texto ("true"/"sim")
nao casavam o isnot(True) do banco.status: questao em Curadoria/
arquivada contava como disponivel no pessoal, na base e no total
(dedupe idem), embora lista/sessao/pacote ja a excluam (S-641/
S-681). S-653 saneou base_ativada no mesmo servico; a contagem
ficou. "false" em texto segue contando.

Filtro pelo CAST p/ texto: so afirmativa explicita exclui.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s690-")
os.environ.setdefault("DATABASE_URL",
                      "sqlite:///" + os.path.join(_tmp, "test.db"))
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.models import BancoUsuario, Base, Question  # noqa: E402
from app.services import banco  # noqa: E402

DONO = "user:690"


def _db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False,
                      expire_on_commit=False)()
    casos = [(DONO, "Questao boa pessoal s690?"),
             (DONO, "Questao curadoria pessoal s690?"),
             (DONO, "Questao arquivada pessoal s690?"),
             (banco.OWNER_BASE, "Questao boa base s690?"),
             (banco.OWNER_BASE, "Questao curadoria base s690?")]
    ids = []
    for dono, enunciado in casos:
        q = Question(owner_id=dono, subject="Direito Constitucional",
                     topic="Art. 5", statement=enunciado,
                     option_a="A", option_b="B", option_c="C",
                     option_d="D", option_e="E", correct_option="A",
                     answer_verified=True, needs_review=False,
                     arquivada=False)
        db.add(q)
        db.commit()
        ids.append(q.id)
    db.add(BancoUsuario(owner_id=DONO, base_ativada=True))
    db.commit()
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE questions SET needs_review='false', arquivada='false'"
            " WHERE id IN (:a, :b)"), {"a": ids[0], "b": ids[3]})
        conn.execute(text(
            "UPDATE questions SET needs_review=' true ' WHERE id=:i"),
            {"i": ids[1]})
        conn.execute(text(
            "UPDATE questions SET arquivada='sim' WHERE id=:i"),
            {"i": ids[2]})
        conn.execute(text(
            "UPDATE questions SET needs_review='true' WHERE id=:i"),
            {"i": ids[4]})
    db.expire_all()
    return db


def test_status_nao_conta_curadoria_arquivada_texto():
    db = _db()
    out = banco.status(db, DONO)
    assert out == {"base_ativada": True, "questoes_pessoais": 1,
                   "questoes_base": 1, "total": 2}, out


if __name__ == "__main__":
    test_status_nao_conta_curadoria_arquivada_texto()
    print("S-690 OK")
