"""S-803: coluna de enunciado "texto"/"comando" na planilha
importava zero questoes (so enunciado/pergunta/questao
valiam). Sao cabecas fracas, como "questao": havendo coluna
"enunciado" de verdade na mesma planilha, ela manda e o
"texto" (texto-base) nao vira enunciado nem numero."""
import unittest

from backend.tests._s738_harness import csv_com_coluna  # noqa: F401
from backend.app.services.ingestion import _csv_texto

LINHA = ("Assinale a correta sobre o tema aqui apresentado?;"
         "um;dois;tres;quatro;cinco;B\n")


class TestS803(unittest.TestCase):
    def test_texto_e_comando_sao_enunciado(self):
        for coluna in ("texto", "comando"):
            saida = _csv_texto(
                f"{coluna};A;B;C;D;E;gabarito\n" + LINHA, ".csv")
            self.assertIn("QUESTAO 1. Assinale a correta", saida,
                          coluna)
            self.assertIn("Gabarito: B", saida, coluna)

    def test_enunciado_de_verdade_manda_sobre_texto(self):
        saida = _csv_texto(
            "texto;enunciado;A;B;C;D;E;gabarito\n"
            "Texto-base de apoio da questao de 2024 aqui.;"
            + LINHA, ".csv")
        self.assertIn("QUESTAO 1. Assinale a correta", saida)
        self.assertNotIn("Texto-base", saida)


if __name__ == "__main__":
    unittest.main()
