"""S-236: etiqueta de parte do banco real usa formas que a selecao
nunca produz: caput com id="caput" (30 itens; selecao caput tem
id=None) e paragrafo id="unico" com acento (3 itens; selecao usa
"unico" sem acento). _parte_bate comparava texto cru, entao essas
33 questoes nunca eram entregues na selecao do trecho, e o rotulo
do paragrafo unico acentuado saia "par. unico" com ordinal errado.
A comparacao e o rotulo passam pela forma canonica da parte, sem
apagar nem reescrever o dado gravado."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services import banco_spider  # noqa: E402


def _valida(**kw):
    q = {
        "id": "bs-s236-1", "lei": "cf88", "artigo": 5, "sufixo": "",
        "adct": False, "topico": "Direitos",
        "enunciado": "Enunciado de teste suficientemente longo?",
        "alts": {"A": "certo", "B": "errado", "C": "x", "D": "y", "E": "z"},
        "gab": "A", "comentario": "CF art. 5o.",
    }
    q.update(kw)
    return q


def test_caput_e_paragrafo_unico_casam_com_a_selecao_do_trecho():
    banco_spider._BANCO = [
        _valida(id="bs-s236-caput", parte={"kind": "caput", "id": "caput"}),
        _valida(id="bs-s236-unico", artigo=37,
                parte={"kind": "paragrafo", "id": "único"}),
        _valida(id="bs-s236-inciso", parte={"kind": "inciso", "id": "III"}),
    ]
    try:
        r_caput = banco_spider.buscar("cf88", "5 caput", 5)
        r_unico = banco_spider.buscar("cf88", "37 parágrafo único", 5)
        r_inciso = banco_spider.buscar("cf88", "5 caput", 5)
    finally:
        banco_spider._BANCO = None
    assert [q["id"] for q in r_caput["questions"]] == ["bs-s236-caput"]
    assert r_caput["questions"][0]["artigo"] == "art. 5º, caput"
    assert [q["id"] for q in r_unico["questions"]] == ["bs-s236-unico"]
    assert r_unico["questions"][0]["artigo"] == "art. 37, parágrafo único"
    # inciso nao entra na selecao do caput (condizencia mantida)
    assert "bs-s236-inciso" not in [q["id"] for q in r_inciso["questions"]]
