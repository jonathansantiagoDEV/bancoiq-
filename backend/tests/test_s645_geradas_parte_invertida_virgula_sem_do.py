"""S-645: parte invertida com virgula escapava do escopo nas geradas.

_citacoes lia a parte antes do artigo so na forma com "do"
("§ 6o do art. 37", S-297/S-512/S-548), mas nao na forma com
virgula ("§ 6o, art. 37", "inciso XXIII, art. 5o",
"alinea b, art. 5o", "caput, art. 37"): a parte sumia da
citacao e questao sobre trecho fora do selecionado era aceita
como se citasse so o artigo. A mesma citacao com a parte
selecionada segue aceita.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/editalize-test.db")

from app.services import questoes_geradas as qg  # noqa: E402

LEI = ("Art. 5 Caput cinco, todos sao iguais perante a lei.\n"
       "XXIII - a propriedade atendera a sua funcao social;\n"
       "Art. 37 Caput trinta e sete, a administracao publica "
       "obedecera aos principios constitucionais.\n"
       "§ 6 As pessoas juridicas responderao pelos danos "
       "causados por seus agentes.\n")


def _q(explanation, artigo):
    return {"statement": "Segundo o trecho selecionado, assinale a correta.",
            "answer": "B", "artigo": artigo,
            "explanation": explanation,
            "options": {"A": "Primeira afirmativa falsa sobre o trecho.",
                        "B": "Afirmativa verdadeira sobre o trecho selecionado.",
                        "C": "Terceira afirmativa falsa sobre o trecho.",
                        "D": "Quarta afirmativa falsa sobre o trecho.",
                        "E": "Quinta afirmativa falsa sobre o trecho."}}


def _aceitas(explanation, artigo, selection):
    trecho, labels, faltantes = qg.extract_selected(LEI, selection)
    assert not faltantes, (faltantes, labels)
    out = []
    qg._validar([_q(explanation, artigo)], out, set(), 10,
                trecho=trecho, labels=labels)
    return out


def test_parte_invertida_com_virgula_fora_do_trecho_rejeitada():
    # so o caput selecionado; a explicacao cita outro trecho
    assert _aceitas("Conforme o § 6º, art. 37, ha responsabilidade "
                    "pelos danos.", "art. 37", "37 caput") == []
    assert _aceitas("O inciso XXIII, art. 5º, protege a propriedade.",
                    "art. 5", "5 caput") == []
    assert _aceitas("A alínea b, art. 5º, trata do tema citado.",
                    "art. 5", "5 caput") == []
    # so o paragrafo selecionado; a explicacao cita o caput
    assert _aceitas("Conforme o caput, art. 37, valem os principios.",
                    "art. 37", "37 § 6") == []


def test_parte_invertida_com_virgula_no_trecho_aceita():
    assert len(_aceitas("Conforme o § 6º, art. 37, ha responsabilidade "
                        "pelos danos.", "art. 37", "37 § 6")) == 1
    assert len(_aceitas("Conforme o caput, art. 37, valem os principios.",
                        "art. 37", "37 caput")) == 1
    assert len(_aceitas("O inciso XXIII, art. 5º, protege a propriedade.",
                        "art. 5", "5 XXIII")) == 1


if __name__ == "__main__":
    test_parte_invertida_com_virgula_fora_do_trecho_rejeitada()
    test_parte_invertida_com_virgula_no_trecho_aceita()
    print("S-645 OK")
