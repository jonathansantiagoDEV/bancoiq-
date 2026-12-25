"""S-193 varredura 2026-12-24: comentarios oficiais x gabarito invalido.

Mesma classe S-182..S-192: gabarito legado invalido ("F"/" "/alternativa
do gabarito vazia) ou gabarito invalido do catalogo virava "gabarito
conflitante" em aplicar(): questao oficial ia para a Curadoria
(needs_review) e o comentario real nunca era aplicado. E _casa usava a
letra crua do catalogo como chave: gab="b" minusculo nao achava a
alternativa na questao, a conferencia da alternativa correta era pulada
e o casamento passava mesmo com a alternativa divergente.
Conflito de verdade (valido x valido diferente) segue na Curadoria.
"""
import os
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s193-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"

from app import main as main_mod  # noqa: E402,F401
from app.database import SessionLocal  # noqa: E402
from app.models import Question, SourceFile  # noqa: E402
from app.services import comentarios_oficiais as co  # noqa: E402

ENUN = ("Assinale a alternativa correta sobre atos administrativos "
        "e seus atributos legais.")
OPTS = {"A": "alfa", "B": "beta", "C": "gama", "D": "delta", "E": "epsilon"}


def _item(**kw):
    base = dict(orgao="TJMA", ano=2019, nivel="superior", enunciado=ENUN,
                alts={"B": "beta"}, gab="B", comentario="comentario real")
    base.update(kw)
    return base


def _cenario(owner, gab_acervo, item, option_e=None):
    db = SessionLocal()
    try:
        arq = SourceFile(owner_id=owner, original_name="a.pdf",
                         stored_path=f"{_tmp}/a.pdf",
                         mime_type="application/pdf", sha256="c" * 64,
                         extracted_text="texto")
        db.add(arq)
        db.flush()
        q = Question(owner_id=owner, source_file_id=arq.id,
                     subject="Direito Administrativo", topic="Teste",
                     statement=ENUN, option_a=OPTS["A"], option_b=OPTS["B"],
                     option_c=OPTS["C"], option_d=OPTS["D"],
                     option_e=OPTS["E"] if option_e is None else option_e,
                     correct_option=gab_acervo, explanation="",
                     answer_verified=False, needs_review=False,
                     review_reasons="", fonte="oficial_fcc", orgao="TJMA",
                     year=2019, nivel="superior")
        db.add(q)
        db.commit()
        velho = co._cache
        try:
            co._cache = [item]
            rel = co.aplicar(db, owner)
        finally:
            co._cache = velho
        db.expire_all()
        q = db.query(Question).filter_by(owner_id=owner).one()
        return rel, (q.correct_option, q.needs_review, q.explanation)
    finally:
        db.close()


def test_gabarito_legado_invalido_nao_e_conflito():
    rel, estado = _cenario("user:193a", "F", _item())
    assert estado == ("F", False, "comentario real"), (rel, estado)


def test_gabarito_catalogo_invalido_nao_e_conflito():
    rel, estado = _cenario("user:193b", "B", _item(gab="F", alts={}))
    assert estado == ("B", False, "comentario real"), (rel, estado)


def test_gabarito_em_alternativa_vazia_nao_e_conflito():
    rel, estado = _cenario("user:193c", "E", _item(), option_e="")
    assert estado == ("E", False, "comentario real"), (rel, estado)


def test_conflito_valido_x_valido_segue_curadoria():
    rel, estado = _cenario("user:193d", "B",
                           _item(gab="A", alts={"A": "alfa"}))
    assert estado[0] == "B" and estado[1] is True, (rel, estado)
    assert estado[2] == "", (rel, estado)


def test_casa_gab_minusculo_confere_alternativa():
    q = SimpleNamespace(fonte="oficial_fcc", orgao="TJMA", year=2019,
                        nivel="superior", statement=ENUN,
                        option_a="alfa", option_b="outra coisa",
                        option_c="gama", option_d="delta", option_e="epsilon",
                        correct_option="A")
    # gab minusculo do catalogo: alternativa B da questao diverge da
    # correta do catalogo -> nao casa (antes a conferencia era pulada).
    assert co._casa(_item(gab="b"), q) is False
    q.option_b = "beta"
    assert co._casa(_item(gab="b"), q) is True
