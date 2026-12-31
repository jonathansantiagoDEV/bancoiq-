"""S-824: gabarito numerico inline no texto ("Gabarito: 2",
"Gabarito: alternativa 2", "item 2" = posicao da alternativa,
como a celula do CSV S-801 e a IA S-815) importava sem gabarito
e vazava grudado na alternativa E. Fora de 1..5, duplo
("2 ou 3"), numero com prosa ("2 questoes anuladas") ou posicao
de alternativa vazia segue sem gabarito (Curadoria)."""
import unittest

from backend.tests._s738_harness import BODY
from backend.app.services.parsing import parse_questions


def _q(linha_gabarito):
    return parse_questions(
        f"QUESTÃO 1. {BODY}{linha_gabarito}\n"
        f"QUESTÃO 2. {BODY}Gabarito: A\n")


class TestS824(unittest.TestCase):
    def test_numero_e_posicao_da_alternativa(self):
        for linha, letra in (("Gabarito: 2", "B"),
                             ("Gabarito: alternativa 2", "B"),
                             ("Gabarito: item 2", "B"),
                             ("Resposta correta: opção 3", "C"),
                             ("Gabarito: 5.", "E")):
            r = _q(linha)
            self.assertEqual(r["found"], 2, linha)
            self.assertEqual(r["questions"][0]["correct"], letra,
                             linha)
            self.assertEqual(r["questions"][0]["options"]["E"],
                             "quinta alternativa", linha)

    def test_invalido_segue_sem_gabarito(self):
        for linha in ("Gabarito: 0", "Gabarito: 6",
                      "Gabarito: 12", "Gabarito: 2 ou 3",
                      "Gabarito: 2 questões anuladas"):
            r = _q(linha)
            self.assertEqual(r["found"], 2, linha)
            self.assertIsNone(r["questions"][0]["correct"], linha)
        # posicao de alternativa vazia nao prova gabarito
        r = parse_questions(
            "QUESTÃO 1. Assinale a alternativa correta sobre o "
            "tema apresentado no enunciado da questão.\n"
            "A) primeira\nB) segunda\nC) terceira\nD) quarta\n"
            "Gabarito: 5\n"
            f"QUESTÃO 2. {BODY}Gabarito: A\n")
        self.assertIsNone(r["questions"][0]["correct"])


if __name__ == "__main__":
    unittest.main()
