"""S-238: qualificador incompleto/invalido ("5 inciso", "5 §",
"5 inciso ZZZ", "5 alinea 3", "5 § abc", "5 inciso, III") era
descartado em silencio e a selecao virava o artigo inteiro:
buscar() entregava questao de qualquer trecho e a geracao por IA
lia o artigo todo, quebrando a condizencia (mesma classe S-237).
Agora levanta ValueError com instrucao, que as rotas ja traduzem
para 400/erro visivel. Selecao valida nao muda."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.questoes_geradas import _parse_selection, _label  # noqa: E402


def _erro(sel):
    try:
        _parse_selection(sel)
    except ValueError as exc:
        return str(exc)
    raise AssertionError(f"{sel!r} deveria levantar ValueError")


def test_qualificador_pendente_no_fim_nao_vira_artigo_inteiro():
    for sel in ("5 inciso", "5 alinea", "5 §", "5 paragrafo",
                "5 inciso III, alinea", "37 §6 e §"):
        assert "complete" in _erro(sel).lower(), sel


def test_qualificador_invalido_nao_e_descartado():
    for sel in ("5 inciso ZZZ", "5 alinea 3", "5 § abc",
                "5 inciso, III", "5 § e 37"):
        assert "complete" in _erro(sel).lower(), sel


def test_selecao_valida_intacta():
    assert _label(_parse_selection("5 inciso III")[0]) == "art. 5º, III"
    assert _label(_parse_selection("5 alinea B")[0]) == "art. 5º, alínea b"
    assert _label(_parse_selection("37 §6")[0]) == "art. 37, § 6º"
    assert _label(_parse_selection("5 paragrafo unico")[0]) == \
        "art. 5º, parágrafo único"
    assert _label(_parse_selection("5 caput")[0]) == "art. 5º, caput"
    assert [_label(k) for k in _parse_selection("5, 37")] == \
        ["art. 5º", "art. 37"]
