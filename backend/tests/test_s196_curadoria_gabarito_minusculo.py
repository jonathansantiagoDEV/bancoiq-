"""S-196: curadoria.problemas/avisos x gabarito legado minusculo/malformado.

Mesma classe S-182..S-195: gabarito legado minusculo valido ("b") era
"sem gabarito valido" em problemas() — saneamento/revalidacao marcavam
needs_review e a questao ia para a Curadoria mesmo respondível (todas as
outras vias normalizam minuscula). Enunciado/comentario nao-texto e
questao nao-dict derrubavam problemas/avisos com TypeError/AttributeError
em vez de problema legivel (mesma intencao do S-160 nas options).
"""
from app.services.curadoria import avisos, problemas

OPTS = {"A": "alfa", "B": "beta", "C": "gama", "D": "delta", "E": "epsilon"}
STMT = "Questao sobre principios constitucionais da administracao publica?"


def _q(correct="B", **kw):
    q = {"statement": STMT, "options": dict(OPTS), "correct": correct,
         "explanation": "Porque sim, conforme o texto constitucional."}
    q.update(kw)
    return q


def test_minusculo_valido_nao_e_problema():
    assert problemas(_q("b")) == []
    assert problemas(_q(" b ")) == []


def test_invalido_segue_sem_gabarito():
    assert "sem gabarito válido" in problemas(_q("F"))
    assert "sem gabarito válido" in problemas(_q(" "))
    assert "sem gabarito válido" in problemas(_q(None))
    assert "sem gabarito válido" in problemas(_q(2))


def test_minusculo_em_alternativa_vazia_segue_problema():
    q = _q("a", options={**OPTS, "A": "  "})
    assert "sem gabarito válido" in problemas(q)


def test_maiusculo_valido_intacto():
    assert problemas(_q("B")) == []


def test_enunciado_nao_texto_nao_derruba():
    r = problemas(_q(statement=12345))
    assert "enunciado vazio ou curto demais" in r


def test_questao_nao_dict_nao_derruba():
    r = problemas(None)
    assert "sem gabarito válido" in r
    assert avisos(None) == ["sem comentário"]


def test_comentario_nao_texto_nao_derruba():
    assert avisos(_q(explanation=999)) == ["sem comentário"]
    assert avisos(_q()) == []
