"""S-779: coluna CSV de gabarito "opcao_correta"/"item_correto"
(cabeca inline S-506 e campo da IA S-713), "resposta_certa"/
"alternativa_certa" (S-361/S-725), "correct_option"/
"correct_letter" (S-701) e "correto" importava a questao sem
o gabarito que estava na planilha; so "alternativa_correta"/
"letra_correta"/"correta" valiam como coluna."""
import unittest

from backend.tests._s738_harness import csv_com_coluna


class TestS779(unittest.TestCase):
    def test_colunas_de_gabarito(self):
        for coluna in ("opcao_correta", "item_correto",
                       "resposta_certa", "alternativa_certa",
                       "correct_option", "correct_letter", "correto"):
            self.assertIn("Gabarito: B", csv_com_coluna(coluna),
                          coluna)


if __name__ == "__main__":
    unittest.main()
