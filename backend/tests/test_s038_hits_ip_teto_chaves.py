"""S-038: contadores por IP de agents/mcp sem teto de chaves.

agents._hits_ip e mcp_connector._hits_ip guardam uma fila de
timestamps por IP real, e a fila so e limpa quando o MESMO IP volta
(janela de 60s). Os dois sao cobrados antes da autenticacao
(_rate_ip/_rate no _auth), entao enxurrada de IPs distintos sem
chave deixava uma entrada por IP guardada para sempre -- memoria do
processo crescendo sem limite, mesma classe do S-034/S-035, que
cobriram auth.py e main.py mas nao estes dois modulos. Correcao:
teto de chaves com purga das vencidas e saida da mais antiga que
nao esta no teto (balde cheio, que esta limitando alguem, e
preservado).
"""
import os
import sys
import tempfile
import time
from collections import deque

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s038-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi import HTTPException  # noqa: E402

from app import agents, mcp_connector  # noqa: E402


class _Req:
    def __init__(self, ip):
        self.headers = {"x-forwarded-for": ip}
        self.client = None


def _enxurrada(modulo, cobrar, teto_ip):
    teto = getattr(modulo, "_HITS_IP_MAX_CHAVES", 200)
    modulo._HITS_IP_MAX_CHAVES = 200
    modulo._hits_ip.clear()
    try:
        # vitima recente: encheu o balde do proprio IP
        vitima = "203.0.113.7"
        for _ in range(teto_ip):
            cobrar(vitima)
        try:
            cobrar(vitima)
            raise AssertionError("vitima deveria estar limitada")
        except HTTPException as exc:
            assert exc.status_code == 429
        # entrada vencida (janela de 60s ja passou) nao fica guardada
        modulo._hits_ip["198.51.100.9"] = deque([time.time() - 3600])
        # enxurrada de IPs distintos sem chave
        for i in range(300):
            cobrar(f"192.0.{i // 250}.{i % 250}")
        assert len(modulo._hits_ip) <= 200, len(modulo._hits_ip)
        assert "198.51.100.9" not in modulo._hits_ip
        # o balde cheio recente sobrevive a enxurrada: continua 429
        try:
            cobrar(vitima)
            raise AssertionError("limite da vitima foi zerado pela purga")
        except HTTPException as exc:
            assert exc.status_code == 429
    finally:
        modulo._HITS_IP_MAX_CHAVES = teto
        modulo._hits_ip.clear()


def test_agents_hits_ip_nao_cresce_sem_limite():
    _enxurrada(agents, lambda ip: agents._rate_ip(_Req(ip)),
               agents.RATE_IP_PER_MIN)


def test_mcp_hits_ip_nao_cresce_sem_limite():
    cobrar = getattr(mcp_connector, "_rate_ip", None)
    assert cobrar is not None, "mcp sem cobranca central por IP com teto"
    _enxurrada(mcp_connector, lambda ip: cobrar(_Req(ip)),
               mcp_connector.RATE_IP_MIN)
