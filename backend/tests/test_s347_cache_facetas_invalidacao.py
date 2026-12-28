"""S-347: cache de facetas de 60s sem invalidacao nenhuma.

O comentario dizia "importacao limpa o cache", mas _CACHE_FACETAS nao
era limpo em lugar nenhum: importar/apagar/arquivar questao deixava a
contagem velha por ate 60s. Correcao no padrao do S-174 (indice):
impressao digital barata das questoes dos donos conferida a cada
leitura — mudou, recalcula na hora; sem mudanca, cache continua.
"""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s347-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"; os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app import main
from app.models import Base, Question

DONO = "user:347"


def _facetas(db):
    return main.questions_facetas(request=None, filtros={}, preset="",
                                  aluno=DONO, db=db)


def _questao(db, enunciado):
    q = Question(owner_id=DONO, subject="Direito Constitucional",
                 topic="Direitos fundamentais", statement=enunciado,
                 option_a="a", option_b="b", correct_option="A")
    db.add(q); db.commit()
    return q


def test_facetas_refletem_importar_apagar_arquivar_sem_esperar_60s():
    engine = create_engine("sqlite://"); Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    main._CACHE_FACETAS.clear()
    q1 = _questao(db, "Primeira questao das facetas s347?")
    assert _facetas(db)["total"] == 1
    # sem escrita, o cache continua valendo (mesmo objeto)
    assert _facetas(db) is _facetas(db)
    # importar: contagem nova na hora
    q2 = _questao(db, "Segunda questao importada s347?")
    assert _facetas(db)["total"] == 2
    # arquivar: sai da contagem na hora
    q2.arquivada = True; db.commit()
    assert _facetas(db)["total"] == 1
    # apagar: idem
    db.delete(q1); db.commit()
    assert _facetas(db)["total"] == 0
