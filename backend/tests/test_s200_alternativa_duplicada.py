"""S-200 varredura 2026-12-24: alternativa identica repetida.

curadoria.problemas so exigia alternativas preenchidas e gabarito
valido. Questao importada com a mesma alternativa em duas letras
(ex.: A e B com o mesmo texto, gabarito A) passava como boa: quem
marcava a copia (B) errava uma resposta textualmente certa, erro
garantido poluindo estatistica/revisao. Agora vai para a Curadoria
("alternativas duplicadas: A, B") na importacao e na revalidacao.

Acento e pontuacao NAO sao normalizados: em Portugues eles sao a
questao ("a medida" x "a medida" com crase, pontuacao do discurso
indireto) — so caixa e espacos sao ignorados. Acervo real medido:
0 duplicadas exatas em 332 do seed e 1.289 do banco-spider.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services import curadoria  # noqa: E402


def _q(options, correct="A"):
    return {"statement": "Questao valida sobre direitos fundamentais?",
            "options": options, "correct": correct,
            "explanation": "Comentario completo da questao."}


def test_alternativa_identica_vai_para_curadoria():
    q = _q({"A": "O prazo e de 20 dias.", "B": "o prazo e de 20 dias.",
            "C": "O prazo e de 30 dias.", "D": "O prazo e de 60 dias.",
            "E": "Nao ha prazo."})
    assert curadoria.problemas(q) == ["alternativas duplicadas: A, B"], \
        curadoria.problemas(q)


def test_acento_e_pontuacao_diferentes_nao_sao_duplicadas():
    q = _q({"A": "à medida que avança", "B": "a medida que avança",
            "C": "na medida em que avança", "D": "à medida em que avança",
            "E": "na medida que avança"})
    assert curadoria.problemas(q) == [], curadoria.problemas(q)


if __name__ == "__main__":
    test_alternativa_identica_vai_para_curadoria()
    test_acento_e_pontuacao_diferentes_nao_sao_duplicadas()
    print("PASS test_s200_alternativa_duplicada")
