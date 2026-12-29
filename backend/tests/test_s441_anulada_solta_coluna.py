"""S-441: anulada em formato que o S-374 nao cobria vazava/perdia
a tabela: "Questao anulada." sozinha na linha (sem prefixo
Gabarito:) e "Gabarito: —" grudavam na alternativa E; coluna de
gabarito com ANULADA por extenso ("B ANULADA C D") derrubava a
tabela inteira no arquivo separado. Anulada continua SEM
gabarito — nunca inventar letra."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.answer_key import extract_key
from app.services.parsing import parse_questions

_TEXTO = """QUESTÃO 1
Qual a capital do Brasil?
A) Rio de Janeiro
B) Brasília
C) São Paulo
D) Salvador
E) Recife
{marca}

QUESTÃO 2
Qual a capital da Franca?
A) Londres
B) Paris
C) Roma
D) Madri
E) Berlim
Gabarito: B
"""


def test_anulada_solta_e_traco_nao_vazam():
    for marca in ("Questão anulada.", "Questao anulada",
                  "Questão nula.", "Gabarito: —", "Gabarito: -",
                  "Gabarito: –"):
        qs = parse_questions(_TEXTO.format(marca=marca))["questions"]
        assert len(qs) == 2, (marca, qs)
        assert qs[0]["correct"] is None, (marca, qs)
        assert qs[0]["options"]["E"] == "Recife", (marca, qs)
        assert qs[1]["correct"] == "B", (marca, qs)


def test_coluna_anulada_por_extenso_nao_derruba_tabela():
    chave = extract_key("1 2 3 4\nB ANULADA C D")
    assert chave == {1: "B", 3: "C", 4: "D"}, chave
    chave = extract_key("1 2 3\nANULADA B C")
    assert chave == {2: "B", 3: "C"}, chave
