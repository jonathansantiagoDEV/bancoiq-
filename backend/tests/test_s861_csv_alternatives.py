"""S-861: coluna unica de alternativas "alternatives" (schema
em ingles, traducao direta do "alternativas" ja aceito e irma
de "options"/"choices" ja aceitas no CSV e do "alternatives"
da IA S-851) importava zero questoes (texto cru). Colunas
A..E separadas mandam sobre a coluna unica."""
import unittest

from backend.tests._s738_harness import csv_com_coluna  # noqa: F401
from backend.app.services.ingestion import _csv_texto

ENUNCIADO = "Assinale a correta sobre o tema aqui apresentado?"


class TestS861(unittest.TestCase):
    def test_coluna_alternatives(self):
        csv = ("enunciado;alternatives;gabarito\n"
               f"{ENUNCIADO};A) um | B) dois | C) tres | "
               "D) quatro | E) cinco;B\n")
        saida = _csv_texto(csv, ".csv")
        self.assertIn("QUESTAO 1.", saida)
        self.assertIn("B) dois", saida)
        self.assertIn("Gabarito: B", saida)

    def test_colunas_separadas_mandam(self):
        csv = ("enunciado;A;B;C;D;E;alternatives;gabarito\n"
               f"{ENUNCIADO};um;dois;tres;quatro;cinco;"
               "A) x | B) y | C) z;B\n")
        saida = _csv_texto(csv, ".csv")
        self.assertIn("B) dois", saida)
        self.assertNotIn("B) y", saida)


if __name__ == "__main__":
    unittest.main()
