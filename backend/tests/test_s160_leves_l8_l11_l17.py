"""S-160 (reauditoria leves L8+L11+L17 curadoria).

L8: auditoria "approved" repetivel sem fim (historico cresce a cada
chamada), GET detalhe devolve historico sem limite e health anuncia
versao hardcoded v17.16f. Agora approved repetido e idempotente
(nao grava resposta/auditoria nova), historico vem limitado as
ultimas 200 respostas com aviso de truncamento e version sai de
BANCOIQ_VERSION ou "agents-v1".
L11: cronograma/cronometro/estado chamavam create_all em toda
leitura/escrita. Agora usam a garantia uma-vez-por-processo
(_garantir_colunas_modelos, com trava), que cria as tabelas na
primeira chamada e nao faz nada nas seguintes.
L17 (curadoria): problemas() estourava KeyError sem "options"
(ou options nao-dict) e aceitava Certo/Errado com B != "Errado".
Agora devolve problema legivel nos dois casos.
"""
import importlib.util
import os

BASE = os.path.join(os.path.dirname(__file__), "..", "app")


def _ler(*partes):
    with open(os.path.join(BASE, *partes), encoding="utf-8") as f:
        return f.read()


def _curadoria():
    spec = importlib.util.spec_from_file_location(
        "curadoria_s160", os.path.join(BASE, "services", "curadoria.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_l17_problemas_sem_options_nao_estoura():
    cur = _curadoria()
    q = {"statement": "Enunciado suficientemente longo da questao.",
         "correct": "A"}
    problemas = cur.problemas(q)
    assert any("alternativas" in p for p in problemas), problemas
    q2 = dict(q, options="nao-e-dict")
    problemas2 = cur.problemas(q2)
    assert any("alternativas" in p for p in problemas2), problemas2
    q3 = dict(q, options={"A": 123, "B": None})
    assert cur.problemas(q3)  # nao estoura com valor nao-texto


def test_l17_certo_errado_exige_b_errado():
    cur = _curadoria()
    base = {"statement": "Enunciado suficientemente longo da questao.",
            "correct": "A"}
    ok = dict(base, options={"A": "Certo", "B": "Errado"})
    assert cur.problemas(ok) == [], cur.problemas(ok)
    ruim = dict(base, options={"A": "Certo", "B": "Talvez"})
    assert cur.problemas(ruim), "C/E com B != Errado tem que ser problema"


def test_l11_sem_create_all_em_caminho_quente():
    main = _ler("main.py")
    # so boot/garantia podem chamar create_all (2 pontos conhecidos)
    assert main.count("Base.metadata.create_all(bind=engine)") <= 2, \
        main.count("Base.metadata.create_all(bind=engine)")
    for rota in ("cronograma_ler", "cronograma_salvar", "cronometro_ler",
                 "cronometro_salvar", "_estado_itens", "estado_salvar"):
        trecho = main.split(f"def {rota}", 1)[1][:600]
        assert "create_all" not in trecho, rota
        assert "_garantir_schema_uma_vez()" in trecho, rota


def test_l8_auditoria_e_historico():
    agents = _ler("agents.py")
    assert '"version": "v17.16f"' not in agents
    assert "BANCOIQ_VERSION" in agents
    assert "_HISTORICO_MAX = 200" in agents
    assert "history_truncated" in agents
    # approved repetido nao grava de novo
    assert "_ja_aprovada" in agents
