"""S-194 varredura 2026-12-24: seed do acervo x gabarito invalido.

Mesma classe S-182..S-193: _apply_item gravava o gab cru do arquivo
de seed e marcava answer_verified=bool(gab) com needs_review=False.
Um gab fora de A-E ("F"/" "), gabarito em alternativa vazia ou gab
nao-texto entrava como questao conferida impossivel de acertar, sem
passar pela Curadoria; gab minusculo ("b") era gravado minusculo.
Em _preencher_vazios, gabarito gravado invalido ("F") era truthy e
bloqueava o preenchimento pelo gab valido do seed novo, e gab
invalido do seed preenchia questao sem gabarito como conferida.
Gabarito valido gravado (correcao manual) segue intocado.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s194-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"

from app.models import Question  # noqa: E402
from app.services import seed  # noqa: E402

ALTS = {"A": "alfa", "B": "beta", "C": "gama", "D": "delta", "E": "epsilon"}


def _item(**kw):
    base = dict(id="1", disciplina_edital="Direito Administrativo",
                topico="Atos", enunciado="Assinale a correta.",
                alts=dict(ALTS), gab="B", comentario="comentario")
    base.update(kw)
    return base


def _nova(item):
    q = Question(owner_id="dono", source_file_id=1)
    seed._apply_item(q, item)
    return q


def _existente(correct_option, answer_verified=False):
    q = Question(owner_id="dono", source_file_id=1)
    q.subject = "Direito Administrativo"
    q.topic = "Atos"
    q.statement = "Assinale a correta."
    for letra, texto in ALTS.items():
        setattr(q, f"option_{letra.lower()}", texto)
    q.correct_option = correct_option
    q.answer_verified = answer_verified
    return q


def test_apply_gab_invalido_nao_confere_e_vai_para_curadoria():
    for gab in ("F", " ", "", None, 123):
        q = _nova(_item(gab=gab))
        assert q.correct_option is None, (gab, q.correct_option)
        assert q.answer_verified is False, gab
        assert q.needs_review is True, gab


def test_apply_gab_em_alternativa_vazia_nao_confere():
    q = _nova(_item(alts={**ALTS, "B": "  "}))
    assert q.correct_option is None
    assert q.answer_verified is False
    assert q.needs_review is True


def test_apply_gab_minusculo_normaliza_e_confere():
    q = _nova(_item(gab="b"))
    assert q.correct_option == "B"
    assert q.answer_verified is True
    assert q.needs_review is False


def test_apply_alts_malformado_nao_derruba():
    q = _nova(_item(alts="quebrado"))
    assert q.correct_option is None
    assert q.answer_verified is False
    assert q.needs_review is True


def test_preencher_gravado_invalido_recebe_gab_valido_do_seed():
    q = _existente("F")
    assert seed._preencher_vazios(q, _item(gab="B")) is True
    assert q.correct_option == "B"
    assert q.answer_verified is True


def test_preencher_sem_gabarito_nao_recebe_gab_invalido_do_seed():
    q = _existente(None)
    seed._preencher_vazios(q, _item(gab="F"))
    assert q.correct_option is None
    assert q.answer_verified is False


def test_preencher_minusculo_gravado_normaliza():
    q = _existente("b")
    seed._preencher_vazios(q, _item(gab="C"))
    assert q.correct_option == "B"
    # Normalizar a caixa não inventa conferência que não houve.
    assert q.answer_verified is False


def test_preencher_valido_gravado_intocado():
    q = _existente("C", answer_verified=True)
    seed._preencher_vazios(q, _item(gab="B"))
    assert q.correct_option == "C"
    assert q.answer_verified is True


if __name__ == "__main__":
    for nome, fn in sorted(globals().items()):
        if nome.startswith("test_"):
            fn()
            print("ok", nome)
    print("PASS test_s194_seed_gabarito_invalido")
