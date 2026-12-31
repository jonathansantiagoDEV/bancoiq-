import os, sys, types
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
# Idem S-830: stub minimo do banco na arvore parcial.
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
from app.models import ItemRevisao, Question
from app.services import cockpit

AGORA = datetime(2026, 12, 31, 12)

def nova_db():
    eng = create_engine("sqlite://")
    Base.metadata.create_all(
        eng, tables=[Question.__table__, ItemRevisao.__table__])
    db = sessionmaker(bind=eng)()
    q = Question(owner_id="user:1", subject="Direito Constitucional",
                 topic="Fundamentos",
                 statement="Enunciado longo o bastante para responder?",
                 option_a="a", option_b="b", option_c="c", option_d="d",
                 option_e="e", correct_option="A", needs_review=False,
                 arquivada=False, answer_verified=True)
    db.add(q); db.commit(); db.refresh(q); qid = q.id
    # Card de erro + card de grifo com vencimento/criado/
    # atualizado legados ilegiveis (padrao S-744). S-830 saneou
    # a leitura no detalhe, mas registrar_erro (sync offline),
    # concluir_item e criar_item_grifo carregavam o ItemRevisao
    # inteiro: 500 para sempre nesses caminhos.
    db.execute(text(
        "INSERT INTO itens_revisao (owner_id, tipo, ref, titulo, "
        "disciplina, topico, etapa, vencimento, concluido, "
        "criado_em, atualizado_em) VALUES "
        "('user:1', 'erro', :q, 'card erro', "
        "'Direito Constitucional', 'Fundamentos', 0, 'lixo', 0, "
        "'lixo', CAST('lixo' AS BLOB)), "
        "('user:1', 'grifo', 'g1', 'card grifo', "
        "'Direito Constitucional', 'Fundamentos', 3, 'lixo', 0, "
        "'lixo', 'lixo')"), {"q": str(qid)})
    db.commit(); db.expunge_all()
    return db, qid

def test_card_com_datas_legadas_nao_500():
    db, qid = nova_db()
    q = db.query(Question).filter_by(id=qid).first()
    # Erro novo reaproveita o card legado e reagenda p/ amanha.
    cockpit.registrar_erro(db, "user:1", q, agora=AGORA)
    db.commit(); db.expunge_all()
    venc = db.execute(text(
        "SELECT vencimento FROM itens_revisao WHERE tipo='erro'"
    )).scalar()
    assert str(venc).startswith("2027-01-01"), venc
    # Concluir o grifo vencido (sem data provavel) na ultima
    # etapa conclui, sem inventar vencimento.
    grifo_id = db.execute(text(
        "SELECT id FROM itens_revisao WHERE tipo='grifo'"
    )).scalar()
    r = cockpit.concluir_item(db, "user:1", grifo_id, agora=AGORA)
    assert r is not None and r["concluido"] is True, r
    assert r["vencimento"] is None, r
    # Recriar o grifo legado tambem nao derruba.
    r2 = cockpit.criar_item_grifo(
        db, "user:1", "g1", "novo titulo", agora=AGORA)
    assert r2["titulo"] == "novo titulo", r2
    # criado_em legado nao e apagado nem reescrito.
    assert db.execute(text(
        "SELECT criado_em FROM itens_revisao WHERE tipo='erro'"
    )).scalar() == "lixo"
