"""S-334: dedup de geradas cortava enunciado normalizado em 160
caracteres; duas questoes distintas com mesmo prefixo colidiam."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s334-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"; os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app import main
from app.models import Base, Question

def _q(enunciado):
    return {"statement": enunciado, "answer": "A",
            "options": {L: f"opcao {L}" for L in "ABCDE"},
            "explanation": "comentario", "artigo": "Art. 5o"}

def test_prefixo_igual_nao_colide():
    engine = create_engine("sqlite://"); Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    prefixo = "Considerando o disposto na Constituicao Federal sobre direitos " * 6
    qs = [_q(prefixo + "qual o prazo da primeira hipotese?"),
          _q(prefixo + "qual o prazo da segunda hipotese, bem diferente?"),
          _q(prefixo + "qual o prazo da primeira hipotese?")]
    n = main._salvar_geradas_no_banco(db, 334, "cf88", "CF/88", qs, "gerada_ia")
    assert n == 2, n
    assert db.query(Question).count() == 2
