"""S-837: coluna de gabarito "respostas_corretas" /
"gabarito_correto" / "respostas_certas" na planilha (mesmo
qualificador ja aceito no nome do arquivo S-827 e na cabeca
inline) importava sem o gabarito que estava na planilha,
embora "resposta_correta"/"resposta_certa" ja valessem.
Coluna de contagem ("questoes_corretas") nao e gabarito."""
import unittest

from backend.tests._s738_harness import csv_com_coluna


class TestS837(unittest.TestCase):
    def test_coluna_corretas_e_certo(self):
        for coluna in ("respostas_corretas", "gabarito_correto",
                       "respostas_certas", "gabaritos_corretos"):
            saida = csv_com_coluna(coluna)
            self.assertIn("QUESTAO 1.", saida, coluna)
            self.assertIn("Gabarito: B", saida, coluna)

    def test_contagem_nao_e_gabarito(self):
        saida = csv_com_coluna("questoes_corretas")
        self.assertIn("QUESTAO 1.", saida)
        self.assertNotIn("Gabarito:", saida)


if __name__ == "__main__":
    unittest.main()
