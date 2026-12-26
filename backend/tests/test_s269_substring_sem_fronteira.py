"""S-269: substring sem fronteira apagava questao e classificava errado.

Pipeline: no completamento S-241, enunciado-tronco da IA contido em
duas questoes distintas do leitor fazia as duas sumirem (extras=0).
Classificacao: token curto casava dentro de outra palavra ("ata" em
data -> redacao oficial, "uniao" em reuniao -> organizacao do
estado, "meta" em metade) e numero de lei casava dentro de numero
maior ("7 053" em "17 053").
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services import classificacao, curadoria, pipeline  # noqa: E402

TRONCO = ("De acordo com o texto da lei complementar que trata da "
          "organizacao da defensoria publica estadual")


def test_tronco_da_ia_nao_apaga_questoes_do_leitor():
    heur = {"questions": [
        {"statement": TRONCO + " assinale a correta sobre a autonomia "
         "funcional do defensor publico", "correct": None},
        {"statement": TRONCO + " assinale a correta sobre o orcamento "
         "anual da instituicao", "correct": None}],
        "found": 2, "with_answer": 0}
    ai = {"questions": [{"statement": TRONCO, "correct": "A"}],
          "found": 1, "with_answer": 1}
    completo, extras = pipeline._completar_com_leitor(ai, heur)
    assert extras == 2 and completo["found"] == 3, completo


def test_mesma_questao_contida_continua_deduplicando():
    st = TRONCO + " assinale a alternativa correta sobre a autonomia"
    heur = {"questions": [{"statement": st, "correct": None}],
            "found": 1, "with_answer": 0}
    ai = {"questions": [{"statement": "Questao 1 " + st, "correct": "A"}],
          "found": 1, "with_answer": 1}
    completo, extras = pipeline._completar_com_leitor(ai, heur)
    assert extras == 0 and completo["found"] == 1, completo


def test_token_curto_nao_casa_dentro_de_outra_palavra():
    # "ata" dentro de "data" nao e redacao oficial
    r = classificacao.classificar_questao(
        "Administração Pública Aplicada às Defensorias", "",
        "A data de entrega do relatorio foi prorrogada pela chefia "
        "do setor responsavel pelo atendimento ao publico.")
    assert not r or "Redação oficial" not in r[1], r
    # "uniao" dentro de "reuniao" nao e organizacao do estado
    r = classificacao.classificar_questao(
        "Conhecimentos Jurídicos e Institucionais", "",
        "A reuniao da equipe tratou do horario de atendimento e da "
        "escala de plantao dos servidores do orgao.")
    assert not r or "Organização do Estado" not in r[1], r


def test_numero_de_lei_nao_casa_dentro_de_numero_maior():
    assert curadoria.classificar(
        None, None, "O codigo 17 053 consta do relatorio interno "
        "de controle de estoque do almoxarifado central.") != \
        "Direito da Pessoa em Situação de Rua"
    # o numero certo continua classificando
    assert curadoria.classificar(
        None, None, "Segundo o Decreto 7.053, a politica nacional "
        "atende a populacao em situacao de rua.") == \
        "Direito da Pessoa em Situação de Rua"
