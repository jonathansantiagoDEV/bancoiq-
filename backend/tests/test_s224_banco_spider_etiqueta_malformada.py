"""S-224: banco_spider._questao_valida nao conferia o tipo da
etiqueta (sufixo/topico/adct/parte.id). adct="false" (texto) e
truthy e a questao casava com selecao ADCT e saia rotulada
"ADCT art. ..." sem ser; parte.id em lista virava repr no rotulo
(", ['III']") na selecao de artigo inteiro; topico nao-texto saia
para a tela. Item malformado e ignorado, igual S-172/S-199; dado
real (1.289 itens) ja tem sufixo/topico texto, adct bool e
parte.id texto/int/None."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services import banco_spider  # noqa: E402


def _valida(**kw):
    q = {
        "id": "bs-s224-1", "lei": "cf88", "artigo": 5, "sufixo": "",
        "adct": False, "topico": "Direitos",
        "enunciado": "Enunciado de teste suficientemente longo?",
        "alts": {"A": "certo", "B": "errado", "C": "x", "D": "y", "E": "z"},
        "gab": "A", "comentario": "CF art. 5o.",
    }
    q.update(kw)
    return q


def test_etiqueta_malformada_e_ignorada():
    malformadas = [
        _valida(id="bs-s224-2", adct="false"),
        _valida(id="bs-s224-3", adct=1),
        _valida(id="bs-s224-4", sufixo=["A"]),
        _valida(id="bs-s224-5", topico=["Direitos"]),
        _valida(id="bs-s224-6",
                parte={"kind": "inciso", "id": ["III"]}),
        _valida(id="bs-s224-7",
                parte={"kind": "paragrafo", "id": True}),
    ]
    banco_spider._BANCO = malformadas + [_valida()]
    try:
        r = banco_spider.buscar("cf88", "5", 5)
    finally:
        banco_spider._BANCO = None
    assert [q["id"] for q in r["questions"]] == ["bs-s224-1"]
    q = r["questions"][0]
    assert q["artigo"] == "art. 5º"
    assert q["topico"] == "Direitos"
