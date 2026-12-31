"""S-788: cabeca ordinal "1a questao."/"Questao 1a." (com ª/º,
comum em prova brasileira) voltava found=0: o NFKC vira "ª" em
"a" e nenhuma cabeca casava, embora "QUESTAO 1"/"1o)" ja
valessem. Linha de gabarito ("1a questao: B") nao vira questao."""
import unittest

from backend.tests._s738_harness import BODY
from backend.app.services.parsing import parse_questions


def _prova(cabecas):
    return "\n".join(f"{c} {BODY}Gabarito: B" for c in cabecas)


class TestS788(unittest.TestCase):
    def test_ordinal_antes_da_palavra(self):
        for cabecas in (["1ª questão.", "2ª questão.", "3ª questão."],
                        ["1º questão.", "2º questão.", "3º questão."],
                        ["1ª Questão -", "2ª Questão -", "3ª Questão -"]):
            r = parse_questions(_prova(cabecas))
            self.assertEqual(r["found"], 3, cabecas)
            self.assertEqual([q["number"] for q in r["questions"]],
                             [1, 2, 3], cabecas)
            self.assertEqual([q["correct"] for q in r["questions"]],
                             ["B", "B", "B"], cabecas)

    def test_ordinal_depois_do_numero(self):
        r = parse_questions(_prova(
            ["Questão 1ª.", "Questão 2ª.", "Questão 3ª."]))
        self.assertEqual(r["found"], 3)
        self.assertEqual([q["number"] for q in r["questions"]],
                         [1, 2, 3])

    def test_linha_de_gabarito_nao_vira_questao(self):
        # "1a questao: B" solta apos as questoes e par de gabarito,
        # nao enunciado novo sem alternativas
        texto = _prova(["QUESTÃO 1.", "QUESTÃO 2.", "QUESTÃO 3."])
        r = parse_questions(texto + "\n1ª questão: B\n2ª questão: B\n")
        self.assertEqual(r["found"], 3)


if __name__ == "__main__":
    unittest.main()
