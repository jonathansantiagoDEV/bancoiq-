import os, sys, types
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
# Idem test_s806: stub minimo do banco na arvore parcial.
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
from app.models import (Attempt, DestaqueTexto, ItemRevisao, MapaMental,
                        NotaTopico, Question, RevisaoEspacada, User)
from app.services import cockpit

AGORA = datetime(2026, 12, 31, 12)

def nova_db():
    eng = create_engine("sqlite://")
    Base.metadata.create_all(
        eng, tables=[User.__table__, Question.__table__,
                     Attempt.__table__, RevisaoEspacada.__table__,
                     ItemRevisao.__table__, DestaqueTexto.__table__,
                     MapaMental.__table__, NotaTopico.__table__])
    db = sessionmaker(bind=eng)()
    u = User(email="dono@exemplo.com", name="Teste",
             password_hash="x", email_verificado=True)
    db.add(u); db.commit(); db.refresh(u)
    q = Question(owner_id="user:1", subject="Direito Constitucional",
                 topic="Fundamentos",
                 statement="Enunciado longo o bastante para responder?",
                 option_a="a", option_b="b", option_c="c", option_d="d",
                 option_e="e", correct_option="A", needs_review=False,
                 arquivada=False, answer_verified=True)
    db.add(q); db.commit(); db.refresh(q); qid=q.id
    # Acerto valido antigo + erro com data legivel recente + erro
    # com created_at ilegivel (padrao S-744): sem data provavel o
    # erro nao vira "ultima tentativa" nem encabeca os recentes.
    db.execute(text(
        "INSERT INTO attempts (owner_id, client_id, question_id, "
        "selected_option, is_correct, elapsed_seconds, timed_out, "
        "created_at) VALUES "
        "('user:1', NULL, :q, 'A', 1, 60, 0, '2026-12-29 10:00:00'), "
        "('user:1', NULL, :q, 'B', 0, 60, 0, '2026-12-30 10:00:00'), "
        "('user:1', NULL, :q, 'B', 0, 60, 0, 'lixo')"), {"q": q.id})
    # Datas legadas ilegiveis em tudo que o detalhe carrega.
    db.execute(text("UPDATE questions SET created_at='lixo'"))
    db.execute(text(
        "INSERT INTO destaques_texto (owner_id, client_id, grupo, "
        "scope, rotulo, inicio, fim, cor, texto, contexto_antes, "
        "contexto_depois, nota, tipo, dados, atualizado_em, "
        "criado_em) VALUES "
        "('user:1', 'd1', 'g1', 'lei:cf88:1', "
        "'Direito Constitucional', 0, 6, 'amarelo', 'trecho', '', "
        "'', '', 'destaque', '', 'lixo', 'lixo')"))
    db.execute(text(
        "INSERT INTO mapas_mentais (owner_id, titulo, disciplina, "
        "nome_original, content_type, tamanho, sha256, criado_em) "
        "VALUES ('user:1', 'Mapa 1', 'Direito Constitucional', "
        "'mapa.png', 'image/png', 0, 'abc', 'lixo')"))
    db.execute(text(
        "INSERT INTO notas_topico (owner_id, disciplina, topico, "
        "texto, atualizado_em, criado_em) VALUES ('user:1', "
        "'Direito Constitucional', 'Fundamentos', 'minha nota', "
        "'lixo', 'lixo')"))
    db.execute(text(
        "INSERT INTO itens_revisao (owner_id, tipo, ref, titulo, "
        "disciplina, topico, etapa, vencimento, concluido, "
        "criado_em, atualizado_em) VALUES ('user:1', 'erro', :q, "
        "'card', 'Direito Constitucional', 'Fundamentos', 0, "
        "'lixo', 0, 'lixo', 'lixo')"), {"q": str(q.id)})
    db.commit(); db.expunge_all()
    return db, qid

def test_detalhe_topico_nao_500_com_datas_legadas():
    # S-806/S-818 sanearam topicos/Hoje, mas detalhe_topico lia
    # Attempt.created_at cru e carregava Question/Destaque/Mapa/
    # Nota/Item inteiros: qualquer data legada ilegivel dava 500
    # no detalhe do topico para sempre.
    db, qid = nova_db()
    r = cockpit.detalhe_topico(db, "user:1",
                               "Direito Constitucional", "Fundamentos",
                               agora=AGORA)
    assert r is not None
    # Ultima tentativa provavel e o erro de 30/12 (o lixo nao
    # prova ser posterior): questao segue nos erros da sessao.
    assert r["erros_ids"] == [qid], r
    # Erros recentes: data legivel primeiro, sem data por ultimo.
    assert [e["quando"] for e in r["erros_recentes"]] == [
        "2026-12-30T10:00:00Z", None], r["erros_recentes"]
    assert r["nota"] == "minha nota" and r["nota_atualizada_em"] is None
    assert len(r["anotacoes"]) == 1 and len(r["mapas"]) == 1, r
    assert len(r["itens_revisao"]) == 1, r
    assert r["itens_revisao"][0]["vencimento"] is None, r
    # Leitura nao apaga nem reescreve o dado legado.
    assert not db.dirty
    db.commit()
    assert db.execute(text(
        "SELECT vencimento FROM itens_revisao")).scalar() == "lixo"
