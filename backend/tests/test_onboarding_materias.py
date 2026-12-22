"""Conta nova: sem matérias cadastradas não há matéria do dia nem
preset; matérias são as da própria conta."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.models import Base, User
from app.services import cockpit

def _db():
    e = create_engine("sqlite://")
    Base.metadata.create_all(e)
    return sessionmaker(bind=e)()

def test_sem_materias_sem_materia_do_dia():
    db = _db()
    u = User(email="nova@teste.local", password_hash="x")
    db.add(u); db.commit()
    dono = f"user:{u.id}"
    assert cockpit._materias_da_conta(db, dono) == []
    assert cockpit.preset_efetivo(db, dono) == ""
    hoje = cockpit.hoje(db, dono, disciplina_do_dia="Direito Constitucional")
    assert hoje["disciplina_do_dia"] == ""

def test_materias_da_propria_conta():
    db = _db()
    import json
    u = User(email="a@teste.local", password_hash="x",
             concurso_json=json.dumps({"nome":"TJPB","materias":["Informática"]}))
    db.add(u); db.commit()
    dono = f"user:{u.id}"
    assert cockpit._materias_da_conta(db, dono) == ["Informática"]
    assert cockpit.hoje(db, dono, disciplina_do_dia="Informática")["disciplina_do_dia"] == "Informática"
    # matéria fora do cadastro nunca vira matéria do dia: cai para a
    # grade das matérias da própria conta (Informática), não p/ DH
    assert cockpit.hoje(db, dono, disciplina_do_dia="Direitos Humanos")["disciplina_do_dia"] == "Informática"

if __name__ == "__main__":
    test_sem_materias_sem_materia_do_dia()
    test_materias_da_propria_conta()
    print("ok onboarding materias")
