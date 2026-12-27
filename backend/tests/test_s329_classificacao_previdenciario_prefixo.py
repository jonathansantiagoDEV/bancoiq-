"""S-329 ALTA: classificar_questao testava fora-do-edital pelo
subject cru e tocava Previdenciario pelo prefixo efetivo do
enunciado, gravando como Constitucional. Correcao: disciplina
efetiva (corrigir_disciplina) antes do teste.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.classificacao import classificar_questao


def test_previdenciario_pelo_prefixo_nao_e_tocado():
    r = classificar_questao(
        "Direito Constitucional", "",
        "Direito Previdenciário - Benefícios - Segundo a Constituição "
        "Federal, o art. 5º trata de direitos e garantias individuais "
        "do segurado?")
    assert r is None, r


def test_constitucional_sem_prefixo_segue_classificando():
    r = classificar_questao(
        "Direito Constitucional", "",
        "Segundo a Constituição Federal, o art. 5º trata de direitos "
        "e garantias individuais?")
    assert r is not None and r[0] == "Direito Constitucional", r
