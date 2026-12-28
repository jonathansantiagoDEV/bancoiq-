"""S-344: materia repetida no edital verticalizado sumia — a 2a
ocorrencia (outro bloco, ou mesmo bloco com topicos novos) era
descartada inteira pelo vistos global de validar_mapa."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.services import edital_verticalizado as ev

EDITAL = """
CONHECIMENTOS GERAIS
Direito Constitucional: direitos fundamentais; organizacao do Estado.
Lingua Portuguesa: crase; concordancia verbal.
CONHECIMENTOS ESPECIFICOS
Direito Constitucional: controle de constitucionalidade; processo legislativo.
"""


def _mat(nome, topicos):
    return {"nome": nome, "trecho": f"{nome}: conteudo do edital",
            "topicos": [{"nome": t, "trecho": t} for t in topicos]}


def test_materia_em_dois_blocos_nao_some():
    bruto = {"concurso": {}, "blocos": [
        {"nome": "Conhecimentos Gerais", "materias": [
            _mat("Direito Constitucional", ["direitos fundamentais"])]},
        {"nome": "Conhecimentos Especificos", "materias": [
            _mat("Direito Constitucional", ["controle de constitucionalidade"])]},
    ]}
    mapa, _avisos = ev.validar_mapa(bruto, EDITAL)
    assert len(mapa["blocos"]) == 2, mapa
    assert mapa["blocos"][0]["materias"][0]["topicos"] == ["direitos fundamentais"]
    assert mapa["blocos"][1]["materias"][0]["topicos"] == ["controle de constitucionalidade"]


def test_materia_repetida_no_bloco_funde_topicos():
    bruto = {"concurso": {}, "blocos": [
        {"nome": "Conhecimentos Gerais", "materias": [
            _mat("Direito Constitucional", ["direitos fundamentais"]),
            _mat("Direito Constitucional",
                 ["direitos fundamentais", "organizacao do Estado"]),
        ]}]}
    mapa, _avisos = ev.validar_mapa(bruto, EDITAL)
    materias = mapa["blocos"][0]["materias"]
    assert len(materias) == 1, materias
    assert materias[0]["topicos"] == ["direitos fundamentais",
                                      "organizacao do Estado"], materias
