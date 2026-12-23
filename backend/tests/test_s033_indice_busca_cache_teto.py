"""S-033: cache do indice de busca sem teto.

GET /busca/indice monta o indice inteiro (questoes visiveis, destaques,
mapas, paragrafos de todas as leis com reflow e topicos) e guarda em
_INDICE_CACHE chaveado por (dono, preset), sem eviccao nenhuma: o TTL
so e conferido ao reler a MESMA chave. Visitante troca de id a vontade,
entao cada id novo forcava a montagem completa e deixava uma entrada
nova guardada para sempre — memoria do processo crescendo sem limite
(Render gratuito, 512 MB). Correcao: teto de entradas no cache, com
purga das vencidas e saida da mais antiga; dono recente continua
servido do cache dentro do TTL.
"""
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s033-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.services import cockpit  # noqa: E402

client = TestClient(app)


def test_cache_do_indice_nao_cresce_sem_limite():
    run = uuid.uuid4().hex[:8]
    teto = cockpit._INDICE_CACHE_MAX
    cockpit._INDICE_CACHE.clear()
    # muitos donos distintos (visitante trocando de id): o cache nao
    # pode guardar uma entrada por id para sempre
    for i in range(teto + 10):
        r = client.get(f"/busca/indice?aluno=s033{run}{i:03d}")
        assert r.status_code == 200, (r.status_code, r.text)
    assert len(cockpit._INDICE_CACHE) <= teto, len(cockpit._INDICE_CACHE)
    # o dono mais recente continua no cache (TTL vale): reler devolve
    # sem remontar — a entrada segue a mesma
    ultimo = f"aluno:s033{run}{teto + 9:03d}"
    chaves = [k for k in cockpit._INDICE_CACHE if k[0] == ultimo]
    assert chaves, list(cockpit._INDICE_CACHE)
    guardado = cockpit._INDICE_CACHE[chaves[0]]
    r = client.get(f"/busca/indice?aluno=s033{run}{teto + 9:03d}")
    assert r.status_code == 200, (r.status_code, r.text)
    assert cockpit._INDICE_CACHE[chaves[0]] is guardado
