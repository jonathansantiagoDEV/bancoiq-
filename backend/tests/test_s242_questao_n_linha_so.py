"""S-242 GRAVE: linha so "QUESTAO N" (resto vazio) nunca era inicio
de questao: em _candidates, resto[:1] == "" e "" in ",.;:!?)]" e
True em Python, entao o candidato era descartado como continuacao
de frase. Arquivo nesse formato (comum em PDF de prova/comentada)
ia p/ Curadoria sem gabarito/comentario ou com letra duplicada.
Agora resto vazio e inicio valido; continuacao ", ..." segue fora."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.parsing import parse_questions  # noqa: E402

TEXTO = """QUESTAO 1
Segundo a Constituicao Federal, a Defensoria Publica e instituicao
permanente, essencial a funcao jurisdicional do Estado.
A) verdadeira a afirmacao
B) falsa a afirmacao
C) depende do Estado
D) so vale no ambito federal
E) foi extinta em 1988
Gabarito: A
Comentario: art. 134 da CF/88.

QUESTAO 2
O prazo da Lei de Acesso a Informacao para responder ao pedido e de:
A) 10 dias
B) 20 dias, prorrogaveis por mais 10
C) 30 dias improrrogaveis
D) 5 dias uteis
E) 60 dias
Gabarito: B
Comentario: art. 11, par. 1o, da Lei 12.527/2011.

QUESTAO 3
A revogacao de ato administrativo discricionario valido produz efeitos:
A) retroativos
B) nao retroativos, respeitados os direitos adquiridos
C) nulos desde a origem
D) apenas penais
E) automaticos sobre contratos
Gabarito: B
Comentario: revogacao e merito, efeitos ex nunc.
"""


def test_questao_n_linha_so_e_inicio():
    res = parse_questions(TEXTO)
    assert res["found"] == 3, res
    assert res["with_answer"] == 3, res
    nums = [q["number"] for q in res["questions"]]
    assert nums == [1, 2, 3], nums
    for q in res["questions"]:
        letras = sorted(q["options"].keys())
        assert letras == ["A", "B", "C", "D", "E"], (q["number"], letras)
        assert q["correct"] in ("A", "B"), q


def test_continuacao_questao_n_virgula_nao_e_inicio():
    # "questao 2, Tipo 001): alternativa X" e continuacao de comentario
    # (TRT18 Q30/Q45): nao pode deslocar a cadeia nem virar questao.
    texto = TEXTO.replace(
        "Comentario: art. 134 da CF/88.",
        "Comentario: como visto na questao 1, a resposta e a letra A.\n"
        "questao 2, Tipo 001): alternativa B tambem foi citada aqui.")
    res = parse_questions(texto)
    assert res["found"] == 3, res
    assert [q["number"] for q in res["questions"]] == [1, 2, 3]
