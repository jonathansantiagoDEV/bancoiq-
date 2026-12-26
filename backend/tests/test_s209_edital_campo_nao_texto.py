"""S-209 varredura 2026-12-24: campo nao-texto no mapa do edital.

validar_mapa convertia nome/trecho nao-texto da IA com str(): nome em
lista virava "['Direito Administrativo']", passava na conferencia de
evidencia (o repr contem o nome literal) e a materia/topico entrava
poluido para revisao/salvamento. Idem bloco/concurso. Campo nao-texto
vale vazio e o item e descartado, como em S-196/S-202/S-204..S-208;
item bom do mesmo mapa continua valendo.
"""
import os
import sys
import types

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

if "httpx" not in sys.modules:
    try:
        import httpx  # noqa: F401
    except ModuleNotFoundError:
        _stub = types.ModuleType("httpx")
        _stub.Client = object
        _stub.HTTPError = type("HTTPError", (Exception,), {})
        _stub.InvalidURL = type("InvalidURL", (Exception,), {})
        sys.modules["httpx"] = _stub

from app.services.edital_verticalizado import validar_mapa  # noqa: E402

TEXTO = ("Edital concurso. Direito Administrativo: atos administrativos "
         "e licitacoes. Direito Constitucional: direitos fundamentais. "
         "Prova em 28/02/2027.")


def test_nome_em_lista_nao_vira_materia_com_repr():
    bruto = {"concurso": {"nome": ["Edital"], "cargo": 123,
                          "dataProva": ["2027-02-28"]},
             "blocos": [{"nome": ["Gerais"], "materias": [
                 {"nome": ["Direito Administrativo"],
                  "trecho": ["Direito Administrativo: atos"],
                  "topicos": [{"nome": ["atos administrativos"],
                               "trecho": "atos administrativos"}]},
                 {"nome": "Direito Constitucional",
                  "trecho": "Direito Constitucional: direitos",
                  "topicos": [{"nome": "direitos fundamentais",
                               "trecho": ["direitos fundamentais"]},
                              {"nome": ["direitos fundamentais"],
                               "trecho": "direitos fundamentais"}]}]}]}
    mapa, _avisos = validar_mapa(bruto, TEXTO)
    assert mapa["materias"] == ["Direito Constitucional"], mapa
    assert mapa["blocos"][0]["nome"] == "Edital", mapa
    # topico com trecho em lista nao prova evidencia; nome em lista idem
    assert mapa["blocos"][0]["materias"][0]["topicos"] == [], mapa
    assert mapa["concurso"] == {"nome": "", "cargo": "", "banca": "",
                                "dataProva": ""}, mapa


def test_mapa_bom_continua_igual():
    bruto = {"concurso": {"nome": "Edital", "dataProva": "2027-02-28"},
             "blocos": [{"nome": "Gerais", "materias": [
                 {"nome": "Direito Administrativo",
                  "trecho": "Direito Administrativo: atos administrativos",
                  "topicos": [{"nome": "atos administrativos",
                               "trecho": "atos administrativos"}]}]}]}
    mapa, avisos = validar_mapa(bruto, TEXTO)
    assert mapa["materias"] == ["Direito Administrativo"], mapa
    assert mapa["blocos"][0]["materias"][0]["topicos"] == [
        "atos administrativos"], mapa
    assert mapa["concurso"]["nome"] == "Edital", mapa
    assert mapa["concurso"]["dataProva"] == "2027-02-28", mapa
    assert avisos == [], avisos
