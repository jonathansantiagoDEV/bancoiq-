"""Validação das questões geradas por IA (auditoria item 2).

A IA só pode citar artigo que está no trecho selecionado pelo aluno:
artigo inventado, artigo de outra parte da lei, parágrafo/inciso fora
da seleção, explicação citando outro artigo, explicação com letra de
alternativa (o balanceamento embaralha) ou afirmando distrator como
resposta = questão REJEITADA (nunca corrigida inventando gabarito).
Roda: python tests/test_questoes_geradas_validacao.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services import questoes_geradas as qg  # noqa: E402

LEI = """Art. 37. A administração pública direta e indireta obedecerá aos princípios de legalidade.
§ 6º As pessoas jurídicas de direito público responderão pelos danos que seus agentes causarem.
Art. 5º Todos são iguais perante a lei, sem distinção de qualquer natureza.
XXIII - a propriedade atenderá a sua função social;
Art. 103-A. Poderá ser aprovada súmula vinculante pelo Supremo Tribunal Federal.
"""


def _q(statement="Segundo o trecho, assinale a correta sobre a administração pública.",
       answer="B", artigo="art. 37",
       explanation="O art. 37 impõe legalidade à administração pública direta e indireta.",
       options=None):
    return {"statement": statement, "answer": answer, "artigo": artigo,
            "explanation": explanation,
            "options": options or {
                "A": "A administração pode agir sem base legal expressa.",
                "B": "A administração obedece ao princípio da legalidade.",
                "C": "A administração obedece apenas à moralidade interna.",
                "D": "A administração está dispensada de publicidade.",
                "E": "A administração pode descumprir a lei por conveniência."}}


def _aceitas(raw, selecao):
    trecho, labels, faltantes = qg.extract_selected(LEI, selecao)
    assert not faltantes, (selecao, faltantes)
    out = []
    qg._validar(raw, out, set(), 10, trecho=trecho, labels=labels)
    return out


def main():
    # válida: artigo selecionado, explicação no mesmo artigo, sem letra
    assert len(_aceitas([_q()], "37")) == 1
    # artigo fora da seleção (existe na lei, mas não foi selecionado)
    assert _aceitas([_q(artigo="art. 5º",
                        explanation="O art. 5º garante igualdade perante a lei.")],
                    "37") == []
    # artigo inventado / inexistente no trecho
    assert _aceitas([_q(artigo="art. 999",
                        explanation="O art. 999 impõe legalidade à administração.")],
                    "37") == []
    # explicação cita artigo fora do trecho, mesmo com campo certo
    assert _aceitas([_q(explanation="O art. 37 e o art. 5º impõem legalidade.")],
                    "37") == []
    # explicação ancorada em outro artigo selecionado, não no do campo
    assert _aceitas([_q(explanation="O art. 5º garante igualdade perante a lei.")],
                    "37, 5") == []
    # enunciado citando artigo fora da seleção
    assert _aceitas([_q(statement="Nos termos do art. 5º, assinale a correta.")],
                    "37") == []
    # seleção só do § 6º: citar § 6º passa, caput e outro parágrafo não
    assert len(_aceitas([_q(
        artigo="art. 37, § 6º",
        explanation="O § 6º do art. 37 trata da responsabilidade por danos.")],
        "37 §6")) == 1
    assert _aceitas([_q(artigo="art. 37, caput",
                        explanation="O caput do art. 37 impõe legalidade.")],
                    "37 §6") == []
    assert _aceitas([_q(artigo="art. 37, § 1º",
                        explanation="O § 1º do art. 37 impõe legalidade.")],
                    "37 §6") == []
    # inciso: selecionado passa, inciso fora da seleção parcial não
    assert len(_aceitas([_q(
        artigo="art. 5º, XXIII",
        explanation="O art. 5º, XXIII, exige função social da propriedade.")],
        "5 XXIII")) == 1
    assert _aceitas([_q(artigo="art. 5º, XXIV",
                        explanation="O art. 5º, XXIV, trata da desapropriação.")],
                    "5 XXIII") == []
    # sufixo é parte do artigo: 103 não é 103-A
    assert len(_aceitas([_q(artigo="art. 103-A",
                            explanation="O art. 103-A trata da súmula vinculante.")],
                        "103-A")) == 1
    assert _aceitas([_q(artigo="art. 103",
                        explanation="O art. 103 trata da súmula vinculante.")],
                    "103-A") == []
    # sem artigo ou explicação sem citação: rejeita (não inventa fundamento)
    assert _aceitas([_q(artigo="")], "37") == []
    assert _aceitas([_q(explanation="Porque a administração deve seguir a lei.")],
                    "37") == []
    # explicação com letra: incoerente após o balanceamento, rejeita
    # tanto apontando a correta quanto outra letra
    assert _aceitas([_q(explanation="A alternativa B está certa pelo art. 37.")],
                    "37") == []
    assert _aceitas([_q(explanation="O gabarito é A, conforme o art. 37.")],
                    "37") == []
    # explicação afirmando o texto de um distrator como resposta
    assert _aceitas([_q(explanation=(
        "A resposta correta é: a administração pode agir sem base legal "
        "expressa, conforme o art. 37."))], "37") == []
    # explicação dizendo que o texto da correta está errado
    assert _aceitas([_q(explanation=(
        "Não é verdade que a administração obedece ao princípio da "
        "legalidade, segundo o art. 37."))], "37") == []
    # citar o distrator para refutar continua válido
    assert len(_aceitas([_q(explanation=(
        "O art. 37 impõe legalidade; não é correto dizer que a "
        "administração pode agir sem base legal expressa."))], "37")) == 1
    # seleção repetida do mesmo artigo (inteiro + parte) não quebra
    assert len(_aceitas([_q()], "37, 37 §6")) == 1
    print("QUESTOES GERADAS OK: artigo fora do trecho/inventado, parte fora "
          "da seleção, explicação em outro artigo/com letra/incoerente "
          "rejeitados; válida e refutação aceitas")


if __name__ == "__main__":
    main()
