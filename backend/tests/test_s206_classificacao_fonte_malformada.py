"""S-206 varredura 2026-12-24: fonte de classificacao malformada.

_indice_fontes lia cada arquivo do acervo num try unico: um item
nao-dict, campo nao-texto (enunciado/disciplina/topico em lista) ou
topo fora do formato derrubava a fonte INTEIRA (except: pass) e
nenhuma questao daquela fonte classificava. Item malformado vale
pulado, como em S-196/S-202/S-204/S-205; o resto da fonte entra.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services import classificacao as cl  # noqa: E402
from app.services import curadoria as C  # noqa: E402

ENUNCIADO = "Assinale a alternativa correta sobre direitos fundamentais previstos."
VALIDO_SEED = {"enunciado": ENUNCIADO,
               "disciplina_edital": "Direito Constitucional",
               "topico": "Direitos e garantias individuais"}
ENUNCIADO2 = "Sobre a organizacao administrativa do Estado, assinale a correta."
VALIDO_SPIDER = {"enunciado": ENUNCIADO2, "lei": "cf88", "artigo": "37",
                 "topico": "CF art. 37, caput"}


def _indice(seed, oficiais, spider):
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        (base / "banco-questoes-deduplicado.json").write_text(
            json.dumps(seed), encoding="utf-8")
        (base / "comentarios-oficiais.json").write_text(
            json.dumps(oficiais), encoding="utf-8")
        (base / "banco-spider.json").write_text(
            json.dumps(spider), encoding="utf-8")
        antigo_data, antigo_cache = cl._DATA, cl._INDICE_FONTES
        cl._DATA, cl._INDICE_FONTES = base, None
        try:
            return cl._indice_fontes()
        finally:
            cl._DATA, cl._INDICE_FONTES = antigo_data, antigo_cache


def test_item_malformado_nao_derruba_a_fonte():
    idx = _indice(
        ["lixo", {"enunciado": [ENUNCIADO],
                  "disciplina_edital": "Direito Constitucional",
                  "topico": "Direitos e garantias individuais"},
         VALIDO_SEED],
        {"questoes": []},
        [{"enunciado": ENUNCIADO2, "lei": "cf88", "artigo": "37",
          "topico": ["CF art. 37"]}, VALIDO_SPIDER])
    assert idx[C.norm(ENUNCIADO)][:2] == (
        "Direito Constitucional", "Direitos e garantias individuais")
    assert C.norm(ENUNCIADO2) in idx


def test_topo_fora_do_formato_nao_derruba_as_outras_fontes():
    idx = _indice({"questoes": [VALIDO_SEED]}, ["nao", "dict"],
                  [VALIDO_SPIDER])
    assert C.norm(ENUNCIADO) not in idx  # seed fora do formato: pulado
    assert C.norm(ENUNCIADO2) in idx     # banco-spider continua entrando


def test_valido_continua_igual():
    idx = _indice([VALIDO_SEED], {"questoes": []}, [])
    assert idx == {C.norm(ENUNCIADO): (
        "Direito Constitucional", "Direitos e garantias individuais",
        "seed-auditado")}


if __name__ == "__main__":
    test_item_malformado_nao_derruba_a_fonte()
    test_topo_fora_do_formato_nao_derruba_as_outras_fontes()
    test_valido_continua_igual()
