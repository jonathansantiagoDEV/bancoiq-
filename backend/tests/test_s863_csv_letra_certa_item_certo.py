"""S-863: coluna de gabarito "letra_certa"/"item_certo" (o
"certa/certo" ja vale em resposta_certa/alternativa_certa/
opcao_certa e o "correta/correto" ja valia em letra_correta/
item_correto) na planilha importava sem o gabarito que estava
nela. Coluna de contagem ("letras_certas") nao e gabarito."""
import unittest

from backend.tests._s738_harness import csv_com_coluna


class TestS863(unittest.TestCase):
    def test_colunas_de_gabarito(self):
        for coluna in ("letra_certa", "item_certo"):
            saida = csv_com_coluna(coluna)
            self.assertIn("QUESTAO 1.", saida, coluna)
            self.assertIn("Gabarito: B", saida, coluna)

    def test_contagem_nao_e_gabarito(self):
        saida = csv_com_coluna("letras_certas")
        self.assertIn("QUESTAO 1.", saida)
        self.assertNotIn("Gabarito:", saida)


if __name__ == "__main__":
    unittest.main()
