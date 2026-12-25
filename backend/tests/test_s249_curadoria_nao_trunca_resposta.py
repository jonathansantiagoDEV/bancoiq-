"""S-249 GRAVE: limpar_campo truncava enunciado/alternativa legitimos.

_VAZOU_GABARITO casava resposta/alternativa/gabarito + letra [A-E] sem
caixa: o artigo "a" e a conjuncao "e" viravam gabarito vazado e tudo
dali em diante era cortado ("deve apresentar resposta a situacoes
criticas..." -> "deve apresentar"). Mesma frase que o parsing ja
protegia no ANSWER_INLINE (TRT18 Q45), mas a curadoria nao.

Vazamento de verdade continua saindo: separador ("Resposta: B"),
letra maiuscula ("alternativa A.") ou "letra/alternativa X" explicito.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services import curadoria  # noqa: E402


def test_resposta_com_artigo_ou_conjuncao_nao_trunca():
    casos = [
        "o candidato deve apresentar resposta a situacoes criticas "
        "de forma fundamentada e tempestiva",
        "o candidato deve apresentar resposta e justificativa "
        "fundamentadas no prazo legal previsto",
        "a alternativa a ser adotada pela administracao deve "
        "respeitar o interesse publico sempre",
        "o gabarito a ser divulgado pela banca saira no diario "
        "oficial da uniao amanha cedo",
    ]
    for texto in casos:
        assert curadoria.limpar_campo(texto) == texto, \
            (texto, curadoria.limpar_campo(texto))


def test_vazamento_de_gabarito_continua_saindo():
    assert curadoria.limpar_campo(
        "Nos termos da lei, assinale a correta. Resposta: B. "
        "Comentario qualquer.") == "Nos termos da lei, assinale a correta."
    assert curadoria.limpar_campo(
        "Nos termos da lei, assinale a correta. Gabarito C") == \
        "Nos termos da lei, assinale a correta."
    assert curadoria.limpar_campo(
        "Nos termos da lei, assinale a correta. "
        "Questao 12, Tipo 001): alternativa A. Comentario: porque sim.") == \
        "Nos termos da lei, assinale a correta."
    assert curadoria.limpar_campo(
        "Nos termos da lei, assinale a correta. "
        "resposta correta e a letra d do enunciado") == \
        "Nos termos da lei, assinale a correta."


if __name__ == "__main__":
    test_resposta_com_artigo_ou_conjuncao_nao_trunca()
    test_vazamento_de_gabarito_continua_saindo()
    print("s249 ok")
