"""S-343: facetas e cockpit contavam a mesma questao 2x quando ela
existia na copia pessoal e na base ativada (sessao/busca/status ja
deduplicam por enunciado normalizado, S-289)."""
import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.models import Attempt, BancoUsuario, Base, Question
from app.services import cockpit, metadados


def _db():
    e = create_engine("sqlite://"); Base.metadata.create_all(e)
    db = sessionmaker(bind=e)()
    db.add(BancoUsuario(owner_id="user:1", base_ativada=True))
    comum = dict(subject="Direito Constitucional", topic="Direitos fundamentais",
                 fonte="oficial_fcc", exam_board="FCC", year=2023, nivel="medio",
                 needs_review=False, arquivada=False)
    pessoal = Question(owner_id="user:1", statement="Qual o prazo da LAI?", **comum)
    base_dup = Question(owner_id="local-dev", statement="qual o prazo da lai", **comum)
    base_outra = Question(owner_id="local-dev", statement="Outra questao da base?", **comum)
    pessoal_outra = Question(owner_id="user:1", statement="Questao so pessoal?", **comum)
    db.add_all([pessoal, base_dup, base_outra, pessoal_outra]); db.flush()
    # respondeu na copia da base: respondidas nao pode virar 2 nem sumir
    db.add(Attempt(owner_id="user:1", question_id=base_dup.id, is_correct=True))
    db.commit()
    return db


def test_facetas_nao_conta_duplicata_pessoal_base():
    db = _db()
    r = metadados.facetas(db, ["user:1", "local-dev"], {})
    assert r["total"] == 3, r
    assert len(r["ids"]) == 3, r["ids"]
    disc = {i["valor"]: i["questoes"] for i in r["disciplinas"]}
    assert disc == {"Direito Constitucional": 3}, disc
    assuntos = {i["valor"]: i["questoes"] for i in r["assuntos"]}
    assert sum(assuntos.values()) == 3, assuntos
    assert r["por_fonte"]["oficial_fcc"] == 3, r["por_fonte"]
    anos = {str(i["valor"]): i["questoes"] for i in r["anos"]}
    assert anos.get("2023") == 3, anos


def test_cockpit_nao_conta_duplicata_pessoal_base():
    db = _db()
    dados = cockpit.listar_topicos(db, "user:1")
    assert dados["resumo"]["total_questoes"] == 3, dados["resumo"]
    topico = dados["topicos"][0]
    assert topico["questoes"] == 3, topico
    assert topico["respondidas"] == 1, topico
    assert topico["tentativas"] == 1, topico
