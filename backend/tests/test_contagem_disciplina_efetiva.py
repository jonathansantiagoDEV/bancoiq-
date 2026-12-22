"""Contagem por disciplina bate entre telas: prefixo explícito manda.

Disciplinas contava pelo subject gravado (Constitucional 264) e a lista
de Questões pela disciplina efetiva (293). Cockpit, /disciplinas e as
facetas agora usam corrigir_disciplina + disciplina_canonica, igual à
lista. Banco intocado: correção só na leitura.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.curadoria import corrigir_disciplina, disciplina_canonica


def _contar(rows):
    cont = {}
    for subj, st in rows:
        efetiva, _ = corrigir_disciplina(subj, "", st)
        chave = disciplina_canonica(efetiva)
        cont[chave] = cont.get(chave, 0) + 1
    return cont


def test_prefixo_conta_na_disciplina_certa():
    rows = [
        ("Direito Administrativo",
         "Direito Constitucional - Direitos fundamentais - texto"),
        ("Direito Constitucional", "A CF diz..."),
        ("Direito Administrativo", "Ato administrativo..."),
        ("Português", "Interpretação de texto..."),
    ]
    assert _contar(rows) == {
        "Direito Constitucional": 2,
        "Direito Administrativo": 1,
        "Língua Portuguesa": 1,
    }


if __name__ == "__main__":
    test_prefixo_conta_na_disciplina_certa()
    print("PASS test_contagem_disciplina_efetiva")
