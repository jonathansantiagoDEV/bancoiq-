"""S-035: contador de tetos por hora (_uso_recente) sem teto de chaves.

_limitar_uso_dono guarda uma lista de timestamps por chave
"recurso|dono", onde dono pode ser "ip:<ip real>" para visitante
(registrar, importar_visitante, mapa, destaque, tentativa, sessao,
simulado, item de revisao, nota, reprocessar, acervo pesado). A
janela de 1h so e conferida ao reler a MESMA chave: IP que nunca
volta deixa a entrada guardada para sempre, e cada lista pode ter
ate o teto do recurso (2000 timestamps em destaque/tentativa).
Visitante trocando de IP (ou enxurrada de IPs) = memoria do processo
crescendo sem limite, mesma classe do S-034. Correcao: teto de
chaves com purga das vencidas e saida da mais antiga que nao esta
no teto (balde cheio, que esta limitando alguem, e preservado).
"""
import os
import sys
import tempfile
import time
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s035-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi import HTTPException  # noqa: E402

from app import main  # noqa: E402


def test_uso_recente_nao_cresce_sem_limite():
    run = uuid.uuid4().hex[:8]
    teto = getattr(main, "_USO_MAX_CHAVES", 200)
    main._USO_MAX_CHAVES = 200
    main._uso_recente.clear()
    try:
        # vitima recente: encheu o balde de registrar (10/h por IP)
        vitima = f"ip:203.0.113.{run[:2]}"
        for _ in range(main._LIMITES_USO["registrar"]):
            main._limitar_uso_dono(vitima, "registrar")
        try:
            main._limitar_uso_dono(vitima, "registrar")
            raise AssertionError("vitima deveria estar limitada")
        except HTTPException as exc:
            assert exc.status_code == 429
        # entrada vencida (janela de 1h ja passou) nao fica guardada
        main._uso_recente[f"registrar|ip:198.51.100.{run[:2]}"] = [
            time.time() - 7200]
        # enxurrada de IPs distintos de visitante
        for i in range(300):
            main._limitar_uso_dono(f"ip:192.0.{i // 250}.{i % 250}",
                                   "importar_visitante")
        assert len(main._uso_recente) <= 200, len(main._uso_recente)
        # o balde cheio recente sobrevive a enxurrada: continua 429
        try:
            main._limitar_uso_dono(vitima, "registrar")
            raise AssertionError("limite da vitima foi zerado pela purga")
        except HTTPException as exc:
            assert exc.status_code == 429
    finally:
        main._USO_MAX_CHAVES = teto
        main._uso_recente.clear()
