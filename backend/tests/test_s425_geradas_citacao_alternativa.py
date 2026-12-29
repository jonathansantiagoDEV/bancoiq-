"""S-425: citacao fora do trecho dentro de ALTERNATIVA escapava.

_validar conferia artigo/explicacao/enunciado, mas nao as opcoes:
distrator citando "art. 37" com selecao so do art. 5 era aceito,
contra a regra de gerar somente do trecho selecionado (a IA so
pode citar o que o aluno selecionou). Citacao dentro do trecho
na alternativa continua aceita.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.services import questoes_geradas as qg  # noqa: E402

LEI = ("Art. 5 Caput cinco, todos sao iguais perante a lei.\n"
       "Art. 37 Caput trinta e sete, administracao publica.\n")


def _q(opcao_c):
    return {"statement": "Segundo o trecho selecionado, assinale a correta.",
            "answer": "B", "artigo": "art. 5",
            "explanation": "O art. 5 garante a igualdade perante a lei.",
            "options": {"A": "Primeira afirmativa falsa sobre o trecho.",
                        "B": "Afirmativa verdadeira sobre o trecho selecionado.",
                        "C": opcao_c,
                        "D": "Quarta afirmativa falsa sobre o trecho.",
                        "E": "Quinta afirmativa falsa sobre o trecho."}}


def _aceitas(raw, selecao):
    trecho, labels, faltantes = qg.extract_selected(LEI, selecao)
    assert not faltantes, (selecao, faltantes, labels)
    out = []
    qg._validar(raw, out, set(), 10, trecho=trecho, labels=labels)
    return out


def test_alternativa_citando_fora_do_trecho_rejeitada():
    q = _q("Nos termos do art. 37, a administracao obedece a legalidade.")
    assert _aceitas([q], "5") == []
    # parte fora do trecho tambem: selecao so do caput do art. 5
    q = _q("Conforme o art. 5, § 2, os direitos nao se excluem.")
    assert _aceitas([q], "5 caput") == []


def test_alternativa_citando_dentro_do_trecho_aceita():
    q = _q("Nos termos do art. 5, todos sao iguais perante a lei.")
    assert len(_aceitas([q], "5")) == 1


if __name__ == "__main__":
    test_alternativa_citando_fora_do_trecho_rejeitada()
    test_alternativa_citando_dentro_do_trecho_aceita()
    print("S-425 OK")
