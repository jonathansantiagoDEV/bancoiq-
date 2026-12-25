"""S-201 varredura 2026-12-24: enunciado so de espacos.

curadoria.problemas media o enunciado pelo tamanho cru: 30 espacos
passavam como questao boa (enunciado invisivel na tela, irrespondivel)
e enunciado curto com espacos de enchimento tambem. Agora mede o
texto sem espacos das pontas, como ja fazia com as alternativas.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services import curadoria  # noqa: E402


def _q(statement):
    return {"statement": statement,
            "options": {"A": "Um", "B": "Dois", "C": "Tres",
                        "D": "Quatro", "E": "Cinco"},
            "correct": "A",
            "explanation": "Comentario completo da questao."}


def test_enunciado_so_espacos_vai_para_curadoria():
    assert curadoria.problemas(_q(" " * 30)) == \
        ["enunciado vazio ou curto demais"], curadoria.problemas(_q(" " * 30))
    assert curadoria.problemas(_q("  curta  " + " " * 20)) == \
        ["enunciado vazio ou curto demais"]


def test_enunciado_valido_com_espacos_nas_pontas_passa():
    q = _q("   Questao valida sobre direitos fundamentais?   ")
    assert curadoria.problemas(q) == [], curadoria.problemas(q)


if __name__ == "__main__":
    test_enunciado_so_espacos_vai_para_curadoria()
    test_enunciado_valido_com_espacos_nas_pontas_passa()
    print("PASS test_s201_enunciado_so_espacos")
