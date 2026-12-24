"""S-180 varredura 2026-12-24: leitura em voz, abreviaturas.

preparar_texto expandia "art."/"arts."/"nº" so em minuscula. No inicio
da frase (forma mais comum no enunciado: "Art. 5o da CF/88...") e em
"Lei No 8.112" / "Lei n. 8.112" a abreviatura ia crua para a sintese,
que le "art" em vez de "artigo". Expandir sem distinguir caixa, sem
mexer em palavra que apenas contem a abreviatura.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.leitura_voz import preparar_texto


def test_art_no_inicio_da_frase():
    assert preparar_texto("Art. 5º da CF/88") == (
        "artigo 5º da Constituição Federal de 1988")
    assert preparar_texto("Nos termos do Art. 134") == (
        "Nos termos do artigo 134")


def test_arts_maiusculo():
    assert preparar_texto("Arts. 1º e 2º") == "artigos 1º e 2º"


def test_numero_da_lei():
    assert preparar_texto("Lei Nº 8.112") == "Lei número 8.112"
    assert preparar_texto("Lei n. 8.112/90") == "Lei número 8.112/90"
    assert preparar_texto("Lei nº 8.112") == "Lei número 8.112"


def test_minuscula_segue_igual():
    assert preparar_texto("art. 37, § 6º") == "artigo 37, parágrafo 6"
    assert preparar_texto("arts. 1º e 2º") == "artigos 1º e 2º"


def test_palavra_com_art_nao_e_abreviatura():
    # "arte"/"artigo" por extenso nao podem ser mutilados.
    assert preparar_texto("A arte do artigo") == "A arte do artigo"


if __name__ == "__main__":
    test_art_no_inicio_da_frase()
    test_arts_maiusculo()
    test_numero_da_lei()
    test_minuscula_segue_igual()
    test_palavra_com_art_nao_e_abreviatura()
    print("s180 OK")
