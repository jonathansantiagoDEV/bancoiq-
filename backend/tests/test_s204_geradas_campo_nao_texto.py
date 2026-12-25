"""S-204 varredura 2026-12-24: questao gerada com campo nao-texto.

_validar convertia qualquer campo com str(): enunciado em lista,
alternativa em lista e explicacao/artigo em dict viravam o texto
"['...']" / "{'texto': ...}" e a questao fora do schema da IA era
entregue (e salva marcada gerada_ia) em vez de rejeitada, como ja
fazem curadoria.problemas/saneamento.curar (S-196/S-202).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services import questoes_geradas as qg  # noqa: E402

LEI = ("Art. 37. A administracao publica direta e indireta obedecera "
       "aos principios de legalidade.\n")


def _q(**kw):
    q = {"statement": "Segundo o trecho, assinale a correta sobre a "
                      "administracao publica.",
         "answer": "B", "artigo": "art. 37",
         "explanation": "O art. 37 impoe legalidade a administracao "
                        "publica direta e indireta.",
         "options": {
             "A": "A administracao pode agir sem base legal expressa.",
             "B": "A administracao obedece ao principio da legalidade.",
             "C": "A administracao obedece apenas a moralidade interna.",
             "D": "A administracao esta dispensada de publicidade.",
             "E": "A administracao pode descumprir a lei por conveniencia."}}
    q.update(kw)
    return q


def _aceitas(raw):
    trecho, labels, faltantes = qg.extract_selected(LEI, "37")
    assert not faltantes, faltantes
    out = []
    qg._validar(raw, out, set(), 10, trecho=trecho, labels=labels)
    return out


def test_valida_continua_aceita():
    assert len(_aceitas([_q()])) == 1


def test_campo_nao_texto_rejeita_sem_perder_o_lote():
    opts = dict(_q()["options"])
    opts["B"] = ["A administracao obedece ao principio da legalidade."]
    ruins = [
        _q(statement=["Segundo o trecho, assinale a correta."]),
        _q(options=opts),
        _q(explanation={"texto": "O art. 37 impoe legalidade."}),
        _q(artigo=["art. 37"]),
        _q(answer=["B"]),
    ]
    assert _aceitas(ruins) == []
    # a boa do mesmo lote continua entrando
    assert len(_aceitas(ruins + [_q()])) == 1


if __name__ == "__main__":
    test_valida_continua_aceita()
    test_campo_nao_texto_rejeita_sem_perder_o_lote()
