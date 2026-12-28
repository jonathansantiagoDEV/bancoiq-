"""S-351: citacao de alinea sem a palavra "alinea" ("art. 5, § 2, b",
"art. 5, II, b") escapava da validacao de escopo: _citacoes so
reconhecia "alinea b", entao questao gerada citando alinea fora do
trecho selecionado era aceita."""
import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")
from app.services import questoes_geradas as qg

LEI = ("Art. 5 Caput cinco.\n"
       "§ 1 Paragrafo um:\n"
       "I - inciso um do par um:\n"
       "a) alinea a do inciso um par um;\n"
       "§ 2 Paragrafo dois:\n"
       "II - inciso dois do par dois:\n"
       "a) alinea a do inciso dois par dois;\n"
       "b) alinea b do inciso dois par dois.\n")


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


def test_citacao_le_alinea_pelada():
    assert qg._citacoes("art. 5º, § 2º, b")[0]["alinea"] == "b"
    assert qg._citacoes("art. 5, II, b")[0]["alinea"] == "b"
    assert qg._citacoes("O art. 5º, § 2º, II, b, trata disso.")[0]["alinea"] == "b"
    assert qg._citacoes("O art. 5º, § 1º, a, trata disso.")[0]["alinea"] == "a"
    assert qg._citacoes("art. 5, b")[0]["alinea"] == "b"


def test_alinea_pelada_fora_do_trecho_rejeitada():
    # trecho so do § 1 (alinea a do inciso I): b nao existe nele
    q = _q("art. 5º, § 2º, b", "O art. 5º, § 2º, b, trata disso.")
    assert _aceitas([q], "5 § 1") == []
    q = _q("art. 5, II, b", "O art. 5, II, b, trata disso.")
    assert _aceitas([q], "5 § 1") == []
    # § 2 selecionado, mas so a alinea a dele
    q = _q("art. 5º, § 2º, b", "O art. 5º, § 2º, b, trata disso.")
    assert _aceitas([q], "5 § 2 inciso II alinea a") == []


def test_alinea_pelada_no_trecho_aceita():
    q = _q("art. 5º, § 2º, b", "O art. 5º, § 2º, b, trata disso.")
    assert len(_aceitas([q], "5 § 2")) == 1
    q = _q("art. 5, II, b", "O art. 5, II, b, trata disso.")
    assert len(_aceitas([q], "5 § 2")) == 1
    q = _q("art. 5º, § 1º, a", "O art. 5º, § 1º, a, trata disso.")
    assert len(_aceitas([q], "5 § 1")) == 1


def test_prosa_apos_paragrafo_inciso_nao_vira_alinea():
    # "a"/"e"/"o" de prosa depois da citacao nao sao alinea
    assert qg._citacoes("O art. 5º, § 1º, a administracao deve agir.")[0]["alinea"] is None
    assert qg._citacoes("O art. 5, II, e o prazo corre.")[0]["alinea"] is None
    assert qg._citacoes("O art. 5, II, o direito e garantido.")[0]["alinea"] is None
    q = _q("art. 5º, § 1º", "O art. 5º, § 1º, a regra vale para o caso.")
    assert len(_aceitas([q], "5 § 1")) == 1
