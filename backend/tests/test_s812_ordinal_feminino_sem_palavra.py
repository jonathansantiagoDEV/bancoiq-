"""S-812: cabeca ordinal feminina sem a palavra questao
("1a) ...", "2a. ...", com ª) voltava found=0: o S-788 so
cobria "1a questao"/"Questao 1a" e o NFKC vira "ª" em "a",
sem marcador que o leitor plain reconheca (o "1o)" masculino
ja valia). Linha de gabarito ("1a) B") nao vira questao e
mencao no meio do enunciado nao divide a questao."""
import unittest

from backend.tests._s738_harness import BODY
from backend.app.services.parsing import parse_questions


def _prova(cabecas):
    return "\n".join(f"{c} {BODY}Gabarito: B" for c in cabecas)


class TestS812(unittest.TestCase):
    def test_ordinal_feminino_com_separador(self):
        for cabecas in (["1ª)", "2ª)", "3ª)"],
                        ["1ª.", "2ª.", "3ª."],
                        ["1ª -", "2ª -", "3ª -"]):
            r = parse_questions(_prova(cabecas))
            self.assertEqual(r["found"], 3, cabecas)
            self.assertEqual([q["number"] for q in r["questions"]],
                             [1, 2, 3], cabecas)
            self.assertEqual([q["correct"] for q in r["questions"]],
                             ["B", "B", "B"], cabecas)

    def test_linha_de_gabarito_e_mencao_nao_dividem(self):
        texto = _prova(["QUESTÃO 1.", "QUESTÃO 2.", "QUESTÃO 3."])
        r = parse_questions(texto + "\n1ª) B\n2ª) B\n")
        self.assertEqual(r["found"], 3)
        r = parse_questions(
            "QUESTÃO 1. Considere a 1ª alternativa apresentada "
            "no texto e assinale a correta sobre o tema.\n"
            "A) primeira\nB) segunda\nC) terceira\n"
            "D) quarta\nE) quinta\nGabarito: B\n"
            f"QUESTÃO 2. {BODY}Gabarito: A\n")
        self.assertEqual(r["found"], 2)
        self.assertEqual(r["questions"][0]["correct"], "B")


if __name__ == "__main__":
    unittest.main()
