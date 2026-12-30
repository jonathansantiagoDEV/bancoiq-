"""S-585: alinea de outro paragrafo casava a selecao com paragrafo.

A selecao "5 § 2 I a" carrega o paragrafo ancestral (par, S-345),
mas _parte_bate so conferia kind/id/pai: questao etiquetada na
alinea a do inciso I do § 1 (ou sem paragrafo na etiqueta, que e
indistinguivel) era entregue como se fosse do § 2 -- questao de
outro trecho fingindo ser do selecionado. Com par igual na
etiqueta casa; sem paragrafo na selecao ("5 I a") segue casando.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services import banco_spider  # noqa: E402


def _q(id_, parte):
    return {"id": id_, "lei": "cf88", "artigo": 5, "sufixo": "",
            "enunciado": f"Enunciado da questao {id_}?",
            "alts": {L: f"texto {L} da questao {id_}" for L in "ABCDE"},
            "gab": "A",
            "comentario": "CF, art. 5: texto do trecho selecionado.",
            "parte": parte}


def _entregues(q, selecao):
    original = banco_spider._BANCO
    try:
        banco_spider._BANCO = [q]
        return banco_spider.buscar("cf88", selecao, 1)["entregues"]
    finally:
        banco_spider._BANCO = original


def test_alinea_de_outro_paragrafo_nao_casa():
    do_par1 = _q("bs-s585-par1",
                 {"kind": "alinea", "id": "a", "pai": "I", "par": "1"})
    sem_par = _q("bs-s585-sem-par",
                 {"kind": "alinea", "id": "a", "pai": "I"})
    assert _entregues(do_par1, "5 § 2 I a") == 0
    # sem paragrafo na etiqueta nao da para provar o § 2 (S-306)
    assert _entregues(sem_par, "5 § 2 I a") == 0


def test_alinea_do_paragrafo_certo_e_sem_paragrafo_casam():
    do_par2 = _q("bs-s585-par2",
                 {"kind": "alinea", "id": "a", "pai": "I", "par": "2"})
    sem_par = _q("bs-s585-sem-par",
                 {"kind": "alinea", "id": "a", "pai": "I"})
    assert _entregues(do_par2, "5 § 2 I a") == 1
    assert _entregues(sem_par, "5 I a") == 1
    # pai sendo o proprio paragrafo ja prova o trecho (S-306)
    filha_do_par2 = _q("bs-s585-filha-par2",
                       {"kind": "alinea", "id": "a", "pai": "2"})
    assert _entregues(filha_do_par2, "5 § 2 alinea a") == 1


if __name__ == "__main__":
    test_alinea_de_outro_paragrafo_nao_casa()
    test_alinea_do_paragrafo_certo_e_sem_paragrafo_casam()
    print("S-585 OK")
