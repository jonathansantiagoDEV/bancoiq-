"""S-018: IA da importacao/reparse com teto por usuario.

gerar_questoes ja tinha teto (30/h), mas POST /imports,
POST /provas/catalogo/{id}/importar e POST /imports/{id}/parse
chamavam IA (extract_questions/extract_answer_key) sem teto
nenhum para usuario logado — conta gratuita podia gastar a cota
inteira importando/reprocessando sem parar. E o reparse rodava
_extract/build_questions sincrono no event loop (a importacao ja
usava threadpool justamente porque travava o servidor inteiro).
Correcao: recurso "importar_ia" (30/h) no mesmo limitador, so
quando a IA e permitida (logado); visitante segue sem IA e sem
teto novo. Reparse vira async com run_in_threadpool.
"""
import inspect
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import HTTPException

from app import main


def test_teto_importar_ia_por_dono():
    main._uso_recente.clear()
    teto = main._LIMITES_USO["importar_ia"]
    assert teto == 30
    for _ in range(teto):
        main._limitar_uso_dono("user:7", "importar_ia")
    try:
        main._limitar_uso_dono("user:7", "importar_ia")
        raise AssertionError("passou do teto sem 429")
    except HTTPException as exc:
        assert exc.status_code == 429
    # outro usuario nao e afetado; outro recurso tambem nao
    main._limitar_uso_dono("user:8", "importar_ia")
    main._limitar_uso_dono("user:7", "gerar_questoes")
    main._uso_recente.clear()


def test_rotas_aplicam_teto_e_reparse_async():
    fonte = Path(main.__file__).read_text(encoding="utf-8")
    # as tres rotas que gastam IA na importacao conferem o teto
    assert fonte.count('_limitar_uso_dono(dono, "importar_ia")') == 1
    assert fonte.count('_limitar_uso_dono(aluno, "importar_ia")') == 2
    # reparse fora do event loop, igual a importacao
    assert inspect.iscoroutinefunction(main.reparse)
    trecho = fonte.split("async def reparse")[1].split("@app.")[0]
    assert "run_in_threadpool(_extract" in trecho
    assert "run_in_threadpool(build_questions" in trecho


if __name__ == "__main__":
    test_teto_importar_ia_por_dono()
    test_rotas_aplicam_teto_e_reparse_async()
    print("test_s018 ok")
