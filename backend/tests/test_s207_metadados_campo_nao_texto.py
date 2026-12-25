"""S-207 varredura 2026-12-24: metadado de catalogo malformado.

A importacao de prova oficial monta os metadados direto do item do
catalogo curado (banca/ano/orgao/cargo/nivel do JSON), sem o try que a
rota /imports tem. Campo nao-texto (banca/orgao/cargo em lista, nivel
em lista) derrubava com AttributeError/TypeError (500 cru) e ano/nivel
invalidos com ValueError nao tratado, depois de ja baixar a prova
oficial. Campo nao-texto vale vazio, como em S-196/S-202/S-204/S-205;
ano/nivel invalidos seguem ValueError com mensagem legivel (a rota do
catalogo trata e devolve erro amigavel, sem importar nada).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services import metadados as M  # noqa: E402


def test_campo_nao_texto_vale_vazio():
    meta = M.montar_metadados(banca=["FCC"], ano=2023, orgao={"nome": "DPE"},
                              cargo=["Tecnico"], nivel=["medio"],
                              fonte="oficial_fcc", prova_oficial=True)
    assert meta["banca"] == "" and meta["orgao"] == ""
    assert meta["cargo"] == "" and meta["nivel"] == ""
    assert meta["ano"] == 2023 and meta["fonte"] == "oficial_fcc"


def test_ano_e_nivel_invalidos_seguem_value_error_legivel():
    for kwargs in ({"ano": "20x3"}, {"ano": ["2023"]},
                   {"nivel": "fundamental"}):
        try:
            M.montar_metadados(**kwargs)
        except ValueError:
            continue
        raise AssertionError(f"devia recusar {kwargs}")


def test_valido_continua_igual():
    meta = M.montar_metadados(banca=" FCC ", ano="2023", orgao="DPE-PB",
                              cargo="Tecnico", nivel="medio",
                              fonte="oficial", prova_oficial=True)
    assert meta == {"banca": "FCC", "ano": 2023, "orgao": "DPE-PB",
                    "cargo": "Tecnico", "nivel": "medio",
                    "fonte": "oficial_fcc", "prova_oficial": True}


if __name__ == "__main__":
    test_campo_nao_texto_vale_vazio()
    test_ano_e_nivel_invalidos_seguem_value_error_legivel()
    test_valido_continua_igual()
