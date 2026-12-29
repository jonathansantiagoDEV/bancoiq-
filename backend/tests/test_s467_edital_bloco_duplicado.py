"""S-467: bloco repetido no mesmo chunk do edital verticalizado
saia duplicado na revisao.

validar_mapa fundia materia repetida no mesmo bloco (S-344) e
_mesclar funde bloco repetido entre chunks, mas dentro de um chunk
dois blocos "Conhecimentos Gerais" com materias diferentes viravam
dois blocos homonimos para a pessoa revisar/cadastrar.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/bancoiq-s467.db")

from app.services import edital_verticalizado as ev  # noqa: E402

EDITAL = ("Conhecimentos Gerais: Lingua Portuguesa, interpretacao de texto. "
          "Legislacao da Defensoria, funcoes institucionais. "
          "Conhecimentos Especificos: Direito Constitucional, direitos "
          "fundamentais.")


def test_bloco_repetido_funde():
    bruto = {"concurso": {}, "blocos": [
        {"nome": "Conhecimentos Gerais", "materias": [
            {"nome": "Lingua Portuguesa",
             "trecho": "Lingua Portuguesa, interpretacao de texto",
             "topicos": []}]},
        {"nome": "Conhecimentos Especificos", "materias": [
            {"nome": "Direito Constitucional",
             "trecho": "Direito Constitucional, direitos fundamentais",
             "topicos": []}]},
        {"nome": "conhecimentos gerais", "materias": [
            {"nome": "Legislacao da Defensoria",
             "trecho": "Legislacao da Defensoria, funcoes institucionais",
             "topicos": []}]},
    ]}
    mapa, avisos = ev.validar_mapa(bruto, EDITAL)
    nomes = [b["nome"] for b in mapa["blocos"]]
    assert len(mapa["blocos"]) == 2, mapa
    gerais = mapa["blocos"][0]
    assert [m["nome"] for m in gerais["materias"]] == [
        "Lingua Portuguesa", "Legislacao da Defensoria"], mapa
    assert mapa["materias"] == ["Lingua Portuguesa",
                                "Legislacao da Defensoria",
                                "Direito Constitucional"], mapa


if __name__ == "__main__":
    test_bloco_repetido_funde()
    print("S-467 OK")
