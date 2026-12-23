"""S-036: cache de questoes geradas sem teto (memoria e banco).

_CACHE em app/services/questoes_geradas.py guardava uma entrada por
selecao (lei+selecao+quantidade+texto) para sempre: o TTL de 6h so e
conferido ao reler a MESMA chave, entao selecao que nunca volta fica
na memoria do processo sem limite, mesma classe do S-033/S-034/S-035.
E o cache persistente QuestoesGeradasCache gravava uma linha por
selecao sem purga nenhuma (ultimo_uso existia, mas ninguem apagava):
banco crescendo sem limite com resultado regeneravel. Correcao: teto
de entradas em memoria com purga das vencidas e saida da mais antiga;
no banco, purga do que nao e usado ha muito tempo e teto de linhas
saindo as de uso mais antigo. Cache e regeneravel — nao e dado de
conta, questao do acervo nem progresso de ninguem.
"""
import os
import sys
import tempfile
import time
import uuid
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s036-")
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(_tmp, "s036.db")
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from app import main  # noqa: E402,F401  (cria as tabelas no sqlite de teste)
from app.database import SessionLocal  # noqa: E402
from app.models import QuestoesGeradasCache  # noqa: E402
from app.services import questoes_geradas as qg  # noqa: E402

RESULTADO = {"questions": [{"statement": "q"}], "labels": [], "missing": [],
             "provider": "teste", "pedidas": 5, "entregues": 5, "aviso": ""}


def _guardar_memoria(chave):
    guardar = getattr(qg, "_cache_mem_put", None)
    if guardar is None:  # comportamento de antes da correcao
        qg._CACHE[chave] = (time.time(), RESULTADO)
    else:
        guardar(chave, RESULTADO)


def test_cache_memoria_nao_cresce_sem_limite():
    run = uuid.uuid4().hex[:8]
    teto = getattr(qg, "_CACHE_MAX", 8)
    qg._CACHE_MAX = 8
    qg._CACHE.clear()
    try:
        # entrada vencida: tem de sair na purga, nao ficar para sempre
        qg._CACHE[f"vencida-{run}"] = (time.time() - qg._CACHE_TTL - 60,
                                       RESULTADO)
        for i in range(20):
            _guardar_memoria(f"sel-{run}-{i}")
        assert len(qg._CACHE) <= 8, f"cache com {len(qg._CACHE)} entradas"
        assert f"vencida-{run}" not in qg._CACHE
        # selecao recente continua servida da memoria
        assert f"sel-{run}-19" in qg._CACHE
    finally:
        qg._CACHE_MAX = teto
        qg._CACHE.clear()


def test_cache_banco_tem_teto_e_purga():
    run = uuid.uuid4().hex[:8]
    teto = getattr(qg, "_CACHE_DB_MAX", 5)
    qg._CACHE_DB_MAX = 5
    try:
        db = SessionLocal()
        try:
            db.query(QuestoesGeradasCache).delete()
            db.add(QuestoesGeradasCache(
                hash=f"velha-{run}", dados="{}",
                criado_em=datetime.utcnow() - timedelta(days=200),
                ultimo_uso=datetime.utcnow() - timedelta(days=200)))
            db.commit()
        finally:
            db.close()
        for i in range(8):
            qg._cache_db_put(f"sel-{run}-{i}", RESULTADO)
        db = SessionLocal()
        try:
            hashes = {r.hash for r in db.query(QuestoesGeradasCache).all()}
        finally:
            db.close()
        assert len(hashes) <= 5, f"banco com {len(hashes)} linhas de cache"
        assert f"velha-{run}" not in hashes
        assert f"sel-{run}-7" in hashes
    finally:
        qg._CACHE_DB_MAX = teto
