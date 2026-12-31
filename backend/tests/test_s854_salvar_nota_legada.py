import os, sys, types
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
# Idem test_s830: stub minimo do banco na arvore parcial.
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
from datetime import datetime
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import NotaTopico
from app.services import cockpit

AGORA = datetime(2026, 12, 31, 12)

def test_salvar_nota_com_datas_legadas_ilegiveis():
    # S-830 saneou a leitura da nota no detalhe (defer das datas),
    # mas salvar_nota carregava a NotaTopico inteira nas duas
    # buscas: nota antiga com criado/atualizado ilegivel (padrao
    # S-744, aqui com disciplina/topico em BLOB legivel, que cai
    # na busca legada) dava 500 ao salvar e a nota nunca mais
    # podia ser editada.
    eng = create_engine("sqlite://")
    Base.metadata.create_all(eng, tables=[NotaTopico.__table__])
    db = sessionmaker(bind=eng)()
    db.execute(text(
        "INSERT INTO notas_topico (owner_id, disciplina, topico, "
        "texto, atualizado_em, criado_em) VALUES ('user:1', "
        "CAST('Direito Constitucional' AS BLOB), "
        "CAST('Fundamentos' AS BLOB), 'nota antiga', "
        "'lixo', 'lixo')"))
    db.commit(); db.expunge_all()
    r = cockpit.salvar_nota(db, "user:1", "Direito Constitucional",
                            "Fundamentos", "nota nova", agora=AGORA)
    assert r["ok"] is True, r
    linha = db.execute(text(
        "SELECT disciplina, topico, texto, atualizado_em, "
        "criado_em FROM notas_topico")).fetchall()
    assert len(linha) == 1, linha  # reaproveita, nao duplica
    disciplina, topico, texto, atualizado, criado = linha[0]
    assert (disciplina, topico, texto) == (
        "Direito Constitucional", "Fundamentos", "nota nova"), linha
    assert str(atualizado).startswith("2026-12-31 12:00:00"), linha
    # Dado legado nao e apagado: criado_em ilegivel fica como esta.
    assert criado == "lixo", linha
