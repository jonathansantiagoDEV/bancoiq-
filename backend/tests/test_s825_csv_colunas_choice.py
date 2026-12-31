"""S-825: colunas de alternativas "choice_a".."choice_e" /
"choice_1".."choice_5" na planilha (schema em ingles, mesma
sequencia A..E de alternativa_1..5/opcao_a do S-531) importavam
zero questoes. "choice_6" em diante nao inventa alternativa."""
import unittest

from backend.tests._s738_harness import csv_com_coluna  # noqa: F401
from backend.app.services.ingestion import _csv_texto

LINHA = ("Assinale a correta sobre o tema aqui apresentado?;"
         "um;dois;tres;quatro;cinco;B\n")


class TestS825(unittest.TestCase):
    def test_choice_letra_e_numero(self):
        for colunas in ("choice_a;choice_b;choice_c;choice_d;"
                        "choice_e",
                        "choice_1;choice_2;choice_3;choice_4;"
                        "choice_5"):
            saida = _csv_texto(
                f"enunciado;{colunas};gabarito\n" + LINHA, ".csv")
            self.assertIn("QUESTAO 1. Assinale a correta", saida,
                          colunas)
            self.assertIn("E) cinco", saida, colunas)
            self.assertIn("Gabarito: B", saida, colunas)

    def test_choice_fora_da_faixa_nao_inventa(self):
        saida = _csv_texto(
            "enunciado;choice_6;choice_7;gabarito\n"
            "Assinale a correta sobre o tema aqui?;seis;sete;B\n",
            ".csv")
        self.assertNotIn("QUESTAO 1.", saida)


if __name__ == "__main__":
    unittest.main()
