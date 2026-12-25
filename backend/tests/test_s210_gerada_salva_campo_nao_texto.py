"""S-210 varredura 2026-12-24: gerada salva sem campo nao-texto.

_salvar_geradas_no_banco convertia campo nao-texto com str():
enunciado/alternativa em lista e artigo/explicacao em dict viravam
"['...']"/"{...}" gravados no banco da conta como questao gerada;
options nao-dict derrubava com AttributeError. Campo nao-texto
vale vazio (questao fora do schema nao salva; artigo/explicacao
nao-texto nao poluem a questao boa), como S-204/S-205/S-209.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s210-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")


from app.database import SessionLocal  # noqa: E402
from app.main import _salvar_geradas_no_banco  # noqa: E402
from app.models import Question  # noqa: E402

_OPTS = {"A": "certa", "B": "b", "C": "c", "D": "d", "E": "e"}


def _q(**kw):
    base = {"statement": "Questao gerada valida sobre a lei?",
            "options": dict(_OPTS), "answer": "A",
            "artigo": "Art. 1o", "explanation": "Porque a lei diz."}
    base.update(kw)
    return base


def test_gerada_campo_nao_texto_nao_salva_repr():
    questoes = [
        _q(),
        _q(statement=["Questao gerada em lista sobre a lei?"]),
        _q(statement="Options em lista?", options=["certa", "b"]),
        _q(statement="Alternativa em lista?",
           options={**_OPTS, "A": ["certa"]}),
        _q(statement="Gabarito em lista?", answer=["A"]),
        _q(statement="Artigo e explicacao nao-texto?",
           artigo=["Art. 2o"], explanation={"texto": "x"}),
    ]
    db = SessionLocal()
    try:
        novas = _salvar_geradas_no_banco(
            db, 999210, "lei-inexistente", "Lei teste",
            questoes, "gerada_spider")
        assert novas == 2, novas
        gravadas = db.query(Question).filter(
            Question.owner_id == "user:999210").order_by(
            Question.id).all()
        assert [q.statement for q in gravadas] == [
            "Questao gerada valida sobre a lei?",
            "Artigo e explicacao nao-texto?"], gravadas
        assert gravadas[0].legal_basis == "Art. 1o"
        assert gravadas[1].legal_basis == ""
        assert gravadas[1].explanation == ""
        assert gravadas[1].topic == "Lei teste"
        for q in gravadas:
            assert "[" not in q.statement and "{" not in q.explanation
    finally:
        db.close()
