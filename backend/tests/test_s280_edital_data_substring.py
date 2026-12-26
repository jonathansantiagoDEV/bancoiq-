import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services import edital_verticalizado as ev

TEXTO = ("Conteudo programatico: Direito Administrativo. Parte geral. "
         "Prova em 28/02/2027. Banca FCC.")
def _mapa(data, nome="Direito Administrativo", trecho="Direito Administrativo", concurso=None):
    return ev.validar_mapa(
        {"concurso": concurso or {"nome": "", "cargo": "", "banca": "FCC", "dataProva": data},
         "blocos": [{"nome": "Edital", "materias": [
             {"nome": nome, "trecho": trecho, "topicos": []}]}]}, TEXTO)

def test_data_invalida_ou_inventada_nao_passa():
    assert _mapa("2027-02-30")[0]["concurso"]["dataProva"] == ""
    assert _mapa("2027-13-01")[0]["concurso"]["dataProva"] == ""
    # data valida mas que nao esta escrita no edital = inventada
    assert _mapa("2027-03-15")[0]["concurso"]["dataProva"] == ""

def test_data_escrita_no_edital_passa():
    assert _mapa("2027-02-28")[0]["concurso"]["dataProva"] == "2027-02-28"

def test_nome_dentro_de_outra_palavra_nao_prova():
    mapa, avisos = _mapa("", nome="Arte", trecho="parte geral")
    assert mapa["materias"] == [], mapa
    assert avisos
    # campo do concurso idem: "Ana" dentro de "semana" nao prova
    mapa2, _ = ev.validar_mapa(
        {"concurso": {"nome": "Ana", "cargo": "", "banca": "", "dataProva": ""},
         "blocos": []}, "Cronograma da semana de provas.")
    assert mapa2["concurso"]["nome"] == ""
