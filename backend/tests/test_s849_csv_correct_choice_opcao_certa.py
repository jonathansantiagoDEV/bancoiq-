"""S-849: coluna de gabarito "correct_choice" (schema em
ingles, como "choice_a..e" S-825/"choices" S-838 e o
"correct_option" ja aceito), "answer_key" (nome do quadro de
gabarito no schema da IA) e "opcao_certa" (o "certa" ja vale
em resposta_certa/alternativa_certa e o "opcao_correta" ja
valia) na planilha importava sem o gabarito que estava nela.
Coluna de contagem ("choices_corretas") nao e gabarito."""
import unittest

from backend.tests._s738_harness import csv_com_coluna


class TestS849(unittest.TestCase):
    def test_colunas_de_gabarito(self):
        for coluna in ("correct_choice", "answer_key",
                       "opcao_certa"):
            saida = csv_com_coluna(coluna)
            self.assertIn("QUESTAO 1.", saida, coluna)
            self.assertIn("Gabarito: B", saida, coluna)

    def test_contagem_nao_e_gabarito(self):
        saida = csv_com_coluna("choices_corretas")
        self.assertIn("QUESTAO 1.", saida)
        self.assertNotIn("Gabarito:", saida)


if __name__ == "__main__":
    unittest.main()
