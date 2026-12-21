import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.services import edital_verticalizado as ev

EDITAL = """
EDITAL TJ EXEMPLO - Analista Judiciário - Banca FGV
CONHECIMENTOS GERAIS
Língua Portuguesa: interpretação de texto; crase; concordância verbal.
Raciocínio Lógico: proposições; tabelas-verdade.
CONHECIMENTOS ESPECÍFICOS
Informática: redes de computadores; segurança da informação.
"""

def test_descarta_inventado_e_mantem_do_edital():
    bruto = {"concurso": {"nome": "TJ Exemplo", "cargo": "Analista Judiciário",
                          "banca": "FGV", "dataProva": ""},
             "blocos": [{"nome": "Conhecimentos Gerais", "materias": [
                 {"nome": "Língua Portuguesa", "trecho": "Língua Portuguesa: interpretação de texto",
                  "topicos": [
                      {"nome": "interpretação de texto", "trecho": "interpretação de texto; crase"},
                      {"nome": "direito penal militar", "trecho": "direito penal militar"}]},
                 {"nome": "Direito Penal", "trecho": "Direito Penal: crimes"}]}]}
    mapa, avisos = ev.validar_mapa(bruto, EDITAL)
    assert mapa["materias"] == ["Língua Portuguesa"], mapa
    assert mapa["blocos"][0]["materias"][0]["topicos"] == ["interpretação de texto"]
    assert len(avisos) == 2
    assert mapa["concurso"]["banca"] == "FGV"

def test_sem_ia_nao_inventa():
    original = ev.ai_extract.available
    ev.ai_extract.available = lambda: False
    try:
        try:
            ev.mapear(EDITAL)
            raise AssertionError("devia recusar sem IA")
        except RuntimeError as exc:
            assert "manualmente" in str(exc)
    finally:
        ev.ai_extract.available = original

if __name__ == "__main__":
    test_descarta_inventado_e_mantem_do_edital()
    test_sem_ia_nao_inventa()
    print("ok edital verticalizado")
