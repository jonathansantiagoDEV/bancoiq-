"""S-199: banco_spider._questao_valida aceitava alts incompletas
(so A/B, ou gab fora de A-E presente nas alts) e buscar() estourava
StopIteration no _balancear (que monta A-E), derrubando a rota de
ineditas da Lei seca. So entra questao com alts exatamente A-E e
gab em A-E; dado real (1.289 itens) ja e todo A-E."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services import banco_spider  # noqa: E402


def _valida(**kw):
    q = {
        "id": "bs-s199-1", "lei": "cf88", "artigo": 5, "sufixo": "",
        "enunciado": "Enunciado de teste suficientemente longo?",
        "alts": {"A": "certo", "B": "errado", "C": "x", "D": "y", "E": "z"},
        "gab": "A", "comentario": "CF art. 5o.",
    }
    q.update(kw)
    return q


def test_alts_incompletas_ou_gab_fora_de_a_e_sao_ignoradas():
    malformadas = [
        _valida(id="bs-s199-2", alts={"A": "certo", "B": "errado"}),
        _valida(id="bs-s199-3", alts={"A": "a", "B": "b", "C": "c", "D": "d"}),
        _valida(id="bs-s199-4", gab="F",
                alts={"A": "a", "B": "b", "C": "c", "D": "d", "F": "f"}),
        _valida(id="bs-s199-5", gab="b",
                alts={"a": "a", "b": "b", "c": "c", "d": "d", "e": "e"}),
        _valida(id="bs-s199-6",
                alts={"A": "a", "B": "b", "C": "c", "D": "d", "E": "e", "F": "f"}),
    ]
    banco_spider._BANCO = malformadas + [_valida()]
    try:
        r = banco_spider.buscar("cf88", "5", 5)
    finally:
        banco_spider._BANCO = None
    assert [q["id"] for q in r["questions"]] == ["bs-s199-1"]
    q = r["questions"][0]
    assert sorted(q["options"]) == list("ABCDE")
    assert q["answer"] in tuple("ABCDE")
    assert q["options"][q["answer"]] == "certo"
