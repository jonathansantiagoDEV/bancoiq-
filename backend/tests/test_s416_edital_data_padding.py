"""S-416: data da prova escrita no edital com zero so de um lado
("5/03/2027", "05/3/2027", "05 de marco de 2027") era descartada
pela conferencia de evidencia, embora a data esteja no texto.
Data inventada/fora do edital continua fora (S-280)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.edital_verticalizado import validar_mapa

_BASE = ("Conteudo programatico: Direito Administrativo. Banca FCC. ")


def _data(forma):
    bruto = {"concurso": {"nome": "", "cargo": "", "banca": "FCC",
                          "dataProva": "2027-03-05"},
             "blocos": [{"nome": "Edital", "materias": [
                 {"nome": "Direito Administrativo",
                  "trecho": "Direito Administrativo", "topicos": []}]}]}
    mapa, _ = validar_mapa(bruto, _BASE + f"Prova em {forma}.")
    return mapa["concurso"]["dataProva"]


def test_data_com_zero_de_um_lado_so_confere():
    for forma in ("5/03/2027", "05/3/2027", "05 de março de 2027",
                  "5/3/2027", "05/03/2027", "5 de março de 2027"):
        assert _data(forma) == "2027-03-05", forma


def test_data_fora_do_edital_continua_fora():
    assert _data("06/03/2027") == ""
    assert _data("5/04/2027") == ""
