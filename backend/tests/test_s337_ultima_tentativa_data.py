"""S-337: ultima tentativa era a ultima a CHEGAR (id), nao a mais
recente pela data — sync offline atrasado regredia resumo/erros."""
import os, sys, tempfile
from datetime import datetime, timedelta
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s337-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"; os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app import main
from app.models import Attempt, Base, Question

def test_resumo_usa_data_nao_chegada():
    engine = create_engine("sqlite://"); Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    dono = "user:337"; agora = datetime(2026, 12, 27, 12, 0)
    q = Question(owner_id=dono, subject="Direito Constitucional",
                 topic="Direitos", correct_option="A", option_a="a",
                 option_b="b", statement="Questao s337?")
    db.add(q); db.flush()
    # acerto de hoje chega primeiro; erro de ontem sincroniza depois (id maior)
    db.add(Attempt(owner_id=dono, question_id=q.id, is_correct=True,
                   created_at=agora))
    db.flush()
    db.add(Attempt(owner_id=dono, question_id=q.id, is_correct=False,
                   created_at=agora - timedelta(days=1)))
    db.commit()
    out = main.resumo_tentativas(request=None, aluno=dono, db=db)
    assert out["answered_ids"] == [q.id], out
    assert out["error_ids"] == [], out
