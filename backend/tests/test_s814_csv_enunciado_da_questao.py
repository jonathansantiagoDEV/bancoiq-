"""S-814: coluna de enunciado "enunciado_da_questao"/
"question_text" na planilha importava zero questoes (so
enunciado/pergunta/questao/texto_da_questao e variantes
valiam). Sao cabecas fortes: havendo coluna "texto"
(texto-base) na mesma planilha, o enunciado de verdade
manda e o texto-base nao vira enunciado."""
import unittest

from backend.tests._s738_harness import csv_com_coluna  # noqa: F401
from backend.app.services.ingestion import _csv_texto

LINHA = ("Assinale a correta sobre o tema aqui apresentado?;"
         "um;dois;tres;quatro;cinco;B\n")


class TestS814(unittest.TestCase):
    def test_enunciado_da_questao_e_question_text(self):
        for coluna in ("enunciado_da_questao", "question_text"):
            saida = _csv_texto(
                f"{coluna};A;B;C;D;E;gabarito\n" + LINHA, ".csv")
            self.assertIn("QUESTAO 1. Assinale a correta", saida,
                          coluna)
            self.assertIn("Gabarito: B", saida, coluna)

    def test_enunciado_forte_manda_sobre_texto_base(self):
        saida = _csv_texto(
            "texto;enunciado_da_questao;A;B;C;D;E;gabarito\n"
            "Texto-base de apoio da questao de 2024 aqui.;"
            + LINHA, ".csv")
        self.assertIn("QUESTAO 1. Assinale a correta", saida)
        self.assertNotIn("Texto-base", saida)


if __name__ == "__main__":
    unittest.main()
