import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")
from app.services import questoes_geradas as qg

LEI = """Art. 5º Caput do cinco.
I - inciso um do caput;
II - inciso dois do caput;
Art. 37. Caput do trinta e sete.
§ 1º Primeiro parágrafo.
§ 2º Segundo parágrafo.
"""

def _q(artigo, explanation):
    return {"statement": "Segundo o trecho selecionado, assinale a alternativa correta.",
            "answer": "B", "artigo": artigo, "explanation": explanation,
            "options": {"A": "Primeira afirmativa falsa sobre o trecho.",
                        "B": "Afirmativa verdadeira sobre o trecho selecionado.",
                        "C": "Terceira afirmativa falsa sobre o trecho.",
                        "D": "Quarta afirmativa falsa sobre o trecho.",
                        "E": "Quinta afirmativa falsa sobre o trecho."}}

def _aceitas(raw, selecao):
    trecho, labels, faltantes = qg.extract_selected(LEI, selecao)
    assert not faltantes, (selecao, faltantes)
    out = []
    qg._validar(raw, out, set(), 10, trecho=trecho, labels=labels)
    return out

def test_segundo_inciso_do_intervalo_aceito():
    q = _q("art. 5º, II", "O art. 5º, II, prevê que ninguém será obrigado.")
    assert len(_aceitas([q], "5 I-II")) == 1

def test_segundo_paragrafo_da_selecao_aceito():
    q = _q("art. 37, § 2º", "O art. 37, § 2º, trata do segundo parágrafo.")
    assert len(_aceitas([q], "37 § 1, 37 § 2")) == 1

def test_caput_e_inciso_na_mesma_selecao():
    q = _q("art. 5º, I", "O art. 5º, I, trata do inciso um do caput.")
    assert len(_aceitas([q], "5 caput, 5 I")) == 1
