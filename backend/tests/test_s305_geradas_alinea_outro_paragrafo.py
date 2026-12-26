"""S-305: alinea/inciso citados passavam por escape generico mesmo
nao existindo no trecho (alinea c so do paragrafo 2 aceita em
trecho so do paragrafo 1); rotulo descartava o pai e rejeitava
citacao legitima completa da alinea selecionada."""
import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")
from app.services import questoes_geradas as qg

LEI = ("Art. 5 Caput cinco.\n"
       "§ 1 Paragrafo um:\na) alinea a do par um;\nb) alinea b do par um.\n"
       "§ 2 Paragrafo dois:\na) alinea a do par dois;\nc) alinea c so do par dois.\n")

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
    assert not faltantes, (selecao, faltantes, labels)
    out = []
    qg._validar(raw, out, set(), 10, trecho=trecho, labels=labels)
    return out

def test_alinea_de_outro_paragrafo_rejeitada():
    q = _q("art. 5º, § 1º, alínea c", "O art. 5º, § 1º, alínea c, trata disso.")
    assert _aceitas([q], "5 § 1") == []
    q = _q("art. 5º, alínea c", "O art. 5º, alínea c, trata disso.")
    assert _aceitas([q], "5 § 1") == []
    q = _q("art. 5º, § 1º, IX", "O art. 5º, § 1º, IX, trata disso.")
    assert _aceitas([q], "5 § 1") == []

def test_alinea_do_paragrafo_certo_aceita():
    q = _q("art. 5º, § 1º, alínea a", "O art. 5º, § 1º, alínea a, trata disso.")
    assert len(_aceitas([q], "5 § 1")) == 1
    q = _q("art. 5º, § 2º, alínea a", "O art. 5º, § 2º, alínea a, trata disso.")
    assert len(_aceitas([q], "5 § 2 alinea a")) == 1
