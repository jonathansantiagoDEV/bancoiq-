"""S-361: gabarito com qualificador ("Gabarito definitivo: B",
"Gabarito comentado: A", "Alternativa certa: D") nao era
reconhecido: a linha vazava na ultima alternativa e a questao ia
sem gabarito. Pior: "Resposta certa: B" casava o token CERTA como
gabarito CERTO (em Certo/Errado viraria A, inventado). E
"Resposta correta e a letra C" tambem nao casava."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.parsing import parse_questions

TEXTO = """QUESTÃO 1
Qual e a capital do Brasil, cidade sede do governo federal?
A) Rio de Janeiro
B) Brasilia
C) Sao Paulo
D) Salvador
E) Recife
Gabarito definitivo: B

QUESTÃO 2
Quanto e dois mais dois, na aritmetica elementar dos naturais?
A) Um
B) Dois
C) Tres
D) Quatro
E) Cinco
Gabarito comentado: D

QUESTÃO 3
Qual destes orgaos integra o Poder Judiciario brasileiro?
A) Senado Federal
B) Camara dos Deputados
C) Supremo Tribunal Federal
D) Presidencia da Republica
E) Ministerio Publico
Alternativa certa: C

QUESTÃO 4
Julgue o item a seguir, acerca da Defensoria Publica estadual.
A) Certo
B) Errado
Resposta certa: B

QUESTÃO 5
Qual e o prazo geral de recurso previsto na lei processual?
A) Cinco dias
B) Dez dias
C) Quinze dias
D) Vinte dias
E) Trinta dias
Resposta correta é a letra C
"""


def test_gabarito_qualificado_e_resposta_certa():
    r = parse_questions(TEXTO)
    assert r["found"] == 5, r
    assert [q["correct"] for q in r["questions"]] == \
        ["B", "D", "C", "B", "C"], r
    # a linha do gabarito nao vaza na ultima alternativa
    assert "Gabarito" not in r["questions"][0]["options"]["E"], r
    assert "Gabarito" not in r["questions"][1]["options"]["E"], r


def test_resposta_certa_por_extenso_segue_valendo():
    # "Resposta: certa" (sem letra) continua sendo CERTO em C/E
    r = parse_questions(
        "QUESTÃO 1\nJulgue o item acerca da administracao publica "
        "direta e indireta dos Poderes da Uniao.\n"
        "A) Certo\nB) Errado\nResposta: certa\n")
    assert r["found"] == 1 and r["questions"][0]["correct"] == "A", r
    # "Resposta certa" sozinha (sem letra) nao inventa CERTO
    r = parse_questions(
        "QUESTÃO 1\nJulgue o item acerca da administracao publica "
        "direta e indireta dos Poderes da Uniao.\n"
        "A) Certo\nB) Errado\nResposta certa\n")
    assert r["found"] == 1 and r["questions"][0]["correct"] is None, r
