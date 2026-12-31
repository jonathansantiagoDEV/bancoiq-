import os, sys, types
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
# Stubs minimos da arvore parcial (idem test_s842).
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
try:
    from app.services import sessoes_estudo  # noqa: F401
except ImportError:
    _sess = types.ModuleType("app.services.sessoes_estudo")
    _sess.DURACAO_MAX_SEGUNDOS = 12 * 60 * 60
    _sess._segundos_legado = lambda v: v if isinstance(v, int) else 0
    _sess.resumo = lambda db, dono, tz_offset_minutos=0, agora=None: {
        "segundos_semana": 0, "minutos_hoje": 0,
        "minutos_semana": 0, "em_andamento": False}
    sys.modules["app.services.sessoes_estudo"] = _sess
    import app.services as _pkg
    _pkg.sessoes_estudo = _sess
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import LegalText, User
from app import mcp_connector as mcp

def test_lei_seca_ler_com_fetched_at_e_texto_legados():
    # S-842 saneou questoes/erros, mas lei_seca_ler carregava a
    # LegalText inteira: fetched_at legado ilegivel estourava no
    # processor DateTime e content/url em BLOB legivel (padrao
    # S-744) derrubavam a ferramenta (regex/JSON) -- a lei
    # guardada ficava ilegivel para a IA para sempre.
    eng = create_engine("sqlite://")
    Base.metadata.create_all(
        eng, tables=[User.__table__, LegalText.__table__])
    db = sessionmaker(bind=eng)()
    u = User(email="dono@exemplo.com", name="Teste",
             password_hash="x", email_verificado=True)
    db.add(u); db.commit(); db.refresh(u)
    db.execute(text(
        "INSERT INTO legal_texts (owner_id, key, url, content, "
        "fetched_at, last_error, titulo, disciplina) VALUES "
        "('local-dev', 'cf88', "
        "CAST('https://www.planalto.gov.br/constituicao.htm' "
        "AS BLOB), "
        "CAST('Art. 5 Todos sao iguais perante a lei.' || "
        "char(10) || 'Art. 6 Sao direitos sociais a educacao.' "
        "AS BLOB), 'lixo', '', '', '')"))
    db.commit(); db.expunge_all()
    u = db.query(User).first()
    r = mcp._ferramenta_lei_ler(db, u, {"chave": "cf88", "artigo": 5})
    assert r["texto"].startswith("Art. 5"), r
    assert "Art. 6" not in r["texto"], r
    assert r["baixado_em"] is None, r
    assert r["fonte_oficial"] == \
        "https://www.planalto.gov.br/constituicao.htm", r
    # Leitura nao apaga nem reescreve o dado legado.
    assert not db.dirty
    db.commit()
    assert db.execute(text(
        "SELECT fetched_at FROM legal_texts")).scalar() == "lixo"
