import json, os, sys, types
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
# Idem test_s818: stub minimo do banco na arvore parcial.
try:
    from app.services import banco  # noqa: F401
except ImportError:
    _banco = types.ModuleType("app.services.banco")
    _banco.owners_visiveis = lambda db, dono: [dono]
    _banco.chave_enunciado = lambda statement: ""
    _banco.acervo_visivel = lambda db, dono: True
    sys.modules["app.services.banco"] = _banco
    import app.services as _pkg
    _pkg.banco = _banco
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.config import settings
settings.admin_emails = "admin@exemplo.com"
from app.database import Base
from app.models import User
from app.services import cockpit

def test_preset_e_conta_com_datas_legadas_do_usuario():
    # S-817 saneou usuario_do_token/reset, mas o cockpit carregava
    # o User inteiro (preset_efetivo/_concurso_da_conta/
    # _materias_da_conta/conta_principal): created_at/
    # termos_aceitos_em legados ilegiveis estouravam no processor
    # DateTime e Hoje/preset respondiam 500 para a conta.
    eng = create_engine("sqlite://")
    Base.metadata.create_all(eng, tables=[User.__table__])
    db = sessionmaker(bind=eng)()
    u = User(email="admin@exemplo.com", name="Teste",
             password_hash="x", email_verificado=True,
             concurso_json=json.dumps(
                 {"nome": "DPE-PB", "preset": "dpe-pb",
                  "materias": ["Direito Constitucional"]}))
    db.add(u); db.commit(); db.refresh(u); uid = u.id
    db.execute(text("UPDATE users SET created_at='lixo', "
                    "termos_aceitos_em='lixo'"))
    db.commit(); db.expunge_all()
    assert cockpit.preset_efetivo(db, f"user:{uid}") == "dpe-pb"
    assert cockpit._concurso_da_conta(db, f"user:{uid}")["nome"] == "DPE-PB"
    assert cockpit._materias_da_conta(db, f"user:{uid}") == [
        "Direito Constitucional"]
    assert cockpit.conta_principal(db, f"user:{uid}") is True
    # Leitura nao reescreve o dado legado.
    db.commit()
    assert db.execute(text(
        "SELECT created_at FROM users")).scalar() == "lixo"
