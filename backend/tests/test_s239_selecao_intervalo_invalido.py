"""S-239: intervalo invertido/grande demais e qualificador sem
artigo eram descartados em silencio: "10-5"/"1-999" viravam
selecao vazia sem aviso, "5 X-I"/"5 I-C" viravam o artigo
inteiro e "caput, 5" gerava do artigo 5 inteiro (mesma classe
S-237/S-238). Agora levanta ValueError com instrucao, que as
rotas ja traduzem para 400/erro visivel. Selecao valida intacta."""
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


def test_intervalo_artigos_invertido_ou_grande_nao_some():
    for sel in ("10-5", "10 a 5", "1-999", "5, 10-5", "ADCT 10-5"):
        assert "intervalo" in _erro(sel).lower(), sel


def test_intervalo_incisos_invertido_ou_grande_nao_vira_artigo_inteiro():
    for sel in ("5 X-I", "5 I-C", "5, 37 X-I"):
        assert "intervalo" in _erro(sel).lower(), sel


def test_qualificador_sem_artigo_nao_some():
    for sel in ("caput", "caput, 5", "§ 6", "inciso III", "alinea b",
                "I-X", "incisos", "paragrafos"):
        assert "artigo" in _erro(sel).lower(), sel


def test_selecao_valida_intacta():
    assert [_label(k) for k in _parse_selection("5-7")] == \
        ["art. 5º", "art. 6º", "art. 7º"]
    assert _label(_parse_selection("5 I-III")[0]) == \
        "art. 5º, I, II, III"
    assert _label(_parse_selection("5, caput")[0]) == "art. 5º, caput"
    assert _label(_parse_selection("37 §6")[0]) == "art. 37, § 6º"
    assert len(_parse_selection("1-400")) == 400
