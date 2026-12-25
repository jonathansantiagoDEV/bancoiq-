"""S-227: banco_spider._questao_valida conferia o tipo da etiqueta
(S-224), mas nao o valor: artigo 0/negativo saia rotulado
"art. 0o"/"art. -3o", parte.id vazio/0 virava rotulo ", "/"par. 0o",
sufixo de espaco virava "art. 5- ", id/lei so de espaco ou com
espaco em volta nunca casavam, comentario vazio entregava questao
sem gabarito comentado e topico=None saia null para a tela.
Item malformado e ignorado, igual S-172/S-199/S-224; dado real
(1.289 itens) ja tem artigo>=1, comentario preenchido, topico
texto e sufixo ''/None/letra maiuscula."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services import banco_spider  # noqa: E402


def _valida(**kw):
    q = {
        "id": "bs-s227-1", "lei": "cf88", "artigo": 5, "sufixo": "",
        "adct": False, "topico": "Direitos",
        "enunciado": "Enunciado de teste suficientemente longo?",
        "alts": {"A": "certo", "B": "errado", "C": "x", "D": "y", "E": "z"},
        "gab": "A", "comentario": "CF art. 5o.",
    }
    q.update(kw)
    return q


def test_etiqueta_vazia_ou_fora_de_faixa_e_ignorada():
    malformadas = [
        _valida(id="bs-s227-2", artigo=0),
        _valida(id="bs-s227-3", artigo=-3),
        _valida(id="bs-s227-4", comentario="   "),
        _valida(id="bs-s227-5", topico=None),
        _valida(id="bs-s227-6", parte={"kind": "inciso", "id": ""}),
        _valida(id="bs-s227-7", parte={"kind": "paragrafo", "id": 0}),
        _valida(id="bs-s227-8", sufixo=" "),
        _valida(id="  "),
        _valida(id="bs-s227-9", lei=" cf88 "),
    ]
    banco_spider._BANCO = malformadas + [_valida()]
    try:
        r = banco_spider.buscar("cf88", "5", 5)
    finally:
        banco_spider._BANCO = None
    assert [q["id"] for q in r["questions"]] == ["bs-s227-1"]
    q = r["questions"][0]
    assert q["artigo"] == "art. 5º"
    assert q["topico"] == "Direitos"
