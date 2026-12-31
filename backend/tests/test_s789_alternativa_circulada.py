"""S-789: alternativa circulada (Ⓐ-Ⓔ/ⓐ-ⓔ, comum em PDF/Word)
perdia a questao inteira: o NFKC vira "Ⓐ" em "A" sem marcador e
as alternativas grudavam no enunciado, embora "A)"/"(A)"/"[A]"
ja valessem."""
import unittest

from backend.tests._s738_harness import BODY
from backend.app.services.parsing import parse_questions

ENUNCIADO = ("Assinale a alternativa correta sobre o tema "
             "apresentado no enunciado da questão.")


def _prova(marcadores):
    linhas = [f"{m} {t}" for m, t in zip(
        marcadores,
        ["primeira", "segunda", "terceira", "quarta", "quinta"])]
    return (f"QUESTÃO 1. {ENUNCIADO}\n" + "\n".join(linhas)
            + f"\nGabarito: B\nQUESTÃO 2. {BODY}Gabarito: A\n")


class TestS789(unittest.TestCase):
    def test_circulada_maiuscula_e_minuscula(self):
        for marcadores in ("ⒶⒷⒸⒹⒺ", "ⓐⓑⓒⓓⓔ"):
            r = parse_questions(_prova(marcadores))
            self.assertEqual(r["found"], 2, marcadores)
            q1 = r["questions"][0]
            self.assertEqual(q1["correct"], "B", marcadores)
            self.assertEqual(q1["options"]["A"], "primeira",
                             marcadores)
            self.assertEqual(q1["options"]["E"], "quinta",
                             marcadores)


if __name__ == "__main__":
    unittest.main()
