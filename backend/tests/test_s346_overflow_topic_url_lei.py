"""S-346: overflow de String gera 500 no Postgres (SQLite nao impoe).

Question.topic e String(160): titulo da lei (ate 103) + " — " + artigo
vindo da IA/Spider sem teto estourava a coluna ao salvar a gerada.
LegalText.url e String(500), mas LegalSource aceita 2048: PUT admin com
url oficial longa gravava direto (ou apos o download) e o Postgres
recusava com 500. Correcao: topic cabe em 160 preservando o artigo
(inteiro tambem em legal_basis, Text); url > 500 recusa 400 amigavel
antes de gravar/baixar — truncar url quebraria o endereco.
"""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s346-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"; os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app import main
from app.models import Base, LegalText, Question, User
from app.schemas import LegalSource


def _db():
    engine = create_engine("sqlite://"); Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def _q(artigo, enunciado):
    return {"statement": enunciado, "answer": "A",
            "options": {L: f"opcao {L}" for L in "ABCDE"},
            "explanation": "comentario", "artigo": artigo}


def test_topic_gerada_cabe_na_coluna_sem_perder_artigo():
    db = _db()
    titulo = "Decreto nº 6.949/2009 – Convenção sobre os Direitos das " \
             "Pessoas com Deficiência e Protocolo Facultativo"  # 103
    artigo = "Artigo 24, item 2, alínea b, sobre educação inclusiva"
    artigo_gigante = ("Art. 5º " + "inciso detalhado " * 30).strip()
    n = main._salvar_geradas_no_banco(
        db, 346, "d6949", titulo,
        [_q(artigo, "Primeira questao gerada s346?"),
         _q(artigo_gigante, "Segunda questao gerada s346?")], "gerada_ia")
    assert n == 2
    qs = db.query(Question).order_by(Question.id).all()
    for q in qs:
        assert len(q.topic) <= 160, (len(q.topic), q.topic)
    # artigo que cabe fica inteiro no topic; o gigante fica inteiro
    # em legal_basis (Text), sem perda do dado essencial
    assert qs[0].topic.endswith(artigo), qs[0].topic
    assert qs[1].legal_basis == artigo_gigante


def test_url_lei_longa_recusa_400_sem_gravar():
    db = _db()
    dono = User(email="dono@s346.example", name="Dono",
                password_hash="x")
    db.add(dono); db.commit()
    url = "https://www.planalto.gov.br/ccivil_03/leis/l8069.htm?" + \
          "parametro=" + "a" * 600
    assert 500 < len(url) <= 2048
    try:
        main.legal_set_source(
            "eca", LegalSource(url=url, content="Art. 1º texto colado"),
            aluno=f"user:{dono.id}", db=db)
    except HTTPException as exc:
        assert exc.status_code == 400, exc
    else:
        raise AssertionError("url > 500 foi aceita e gravada")
    assert db.query(LegalText).count() == 0
