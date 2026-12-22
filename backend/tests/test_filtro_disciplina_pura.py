"""Filtro por disciplina puro: prefixo explícito do enunciado manda."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.curadoria import classificar, corrigir_disciplina, disciplina_explicita

def test_prefixo_constitucional_nao_cai_em_administrativo():
    st = "Direito Constitucional - Direitos fundamentais - contraditório Aos litigantes..."
    assert disciplina_explicita(st) == "Direito Constitucional"
    assert classificar("Direito Administrativo", "Processo administrativo", st) == "Direito Constitucional"
    subj, top = corrigir_disciplina("Direito Administrativo", "Processo administrativo", st)
    assert subj == "Direito Constitucional" and top == "Direitos fundamentais"

def test_prefixo_defensoria():
    st = "Legislação da Defensoria - LC 80/1994 - autonomia A Defensoria..."
    assert corrigir_disciplina("Direito Administrativo", "x", st)[0] == "Legislação da Defensoria"

def test_sem_prefixo_nao_mexe():
    assert corrigir_disciplina("Direito Administrativo", "Atos", "Ato administrativo é...") == ("Direito Administrativo", "Atos")

if __name__ == "__main__":
    test_prefixo_constitucional_nao_cai_em_administrativo()
    test_prefixo_defensoria()
    test_sem_prefixo_nao_mexe()
    print("PASS test_filtro_disciplina_pura")

def test_descontaminar_trt17():
    from app.services.curadoria import descontaminar_enunciado, limpar_alternativa
    st = (", Tipo 001): alternativa D. Questão oficial de prova anterior; confira o "
          "fundamento no tema 'Gramática' da disciplina Português. QUESTÃO 18 - "
          "Administrativo - Servidores públicos - Lei 8.112/1990 A Lei no 8.112/1990 estabelece:")
    out = descontaminar_enunciado(st, "Servidores públicos - Lei 8.112/1990")
    assert out.startswith("A Lei no 8.112/1990"), out
    assert "alternativa D" not in out and "Português" not in out
    assert limpar_alternativa("à - a - à 4 TRT17-Conhec.Básicos3") == "à - a - à"
    print("PASS descontaminar")
