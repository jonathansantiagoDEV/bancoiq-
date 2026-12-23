"""S-034: contadores de login/reset em memoria sem teto de chaves.

_falhas (login) e _pedidos_reset (recuperar senha) sao dicts chaveados
por e-mail/IP controlados por quem chama, SEM login: cada e-mail novo
que erra a senha (ou pede reset) deixava uma entrada guardada para
sempre — a janela so e conferida ao reler a MESMA chave, e
reset_bloqueado ainda gravava lista vazia para chave nunca vista.
E-mail aleatorio em loop = memoria do processo crescendo sem limite
(Render gratuito, 512 MB). Correcao: teto de chaves nos dois dicts,
com purga das vencidas e saida da mais antiga; bloqueio recente
continua valendo e chave vazia nao fica guardada.
"""
import os
import sys
import tempfile
import time
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s034-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from app.services import auth as auth_svc  # noqa: E402


def test_falhas_de_login_nao_crescem_sem_limite():
    run = uuid.uuid4().hex[:8]
    teto = auth_svc._FALHAS_MAX_CHAVES
    auth_svc._falhas.clear()
    # vitima recente: errou ate bloquear (par conta+IP = 8)
    vitima = f"vitima{run}@exemplo.com"
    for _ in range(auth_svc._MAX_FALHAS_PAR):
        auth_svc.registrar_falha(vitima, "203.0.113.9")
    assert auth_svc.login_bloqueado(vitima, "203.0.113.9")
    # enxurrada de e-mails distintos (sem login): nao pode guardar
    # uma entrada por e-mail para sempre
    for i in range(teto + 50):
        auth_svc.registrar_falha(f"s034{run}{i}@exemplo.com", f"198.51.100.{i % 250}")
    assert len(auth_svc._falhas) <= teto, len(auth_svc._falhas)
    # o bloqueio recente sobrevive a enxurrada (sai a mais antiga)
    assert auth_svc.login_bloqueado(vitima, "203.0.113.9")


def test_pedidos_reset_nao_crescem_sem_limite():
    run = uuid.uuid4().hex[:8]
    teto = auth_svc._RESET_MAX_CHAVES
    auth_svc._pedidos_reset.clear()
    # so CONSULTAR chave nova nao pode deixar entrada guardada
    for i in range(20):
        assert not auth_svc.reset_bloqueado(f"consulta{run}{i}@exemplo.com|192.0.2.1")
    assert len(auth_svc._pedidos_reset) == 0, len(auth_svc._pedidos_reset)
    # vitima recente bloqueada continua bloqueada apos a enxurrada
    vitima = f"vitima{run}@exemplo.com|203.0.113.9"
    for _ in range(auth_svc._MAX_RESET):
        auth_svc.registrar_pedido_reset(vitima)
    assert auth_svc.reset_bloqueado(vitima)
    for i in range(teto + 50):
        auth_svc.registrar_pedido_reset(f"s034{run}{i}@exemplo.com|198.51.100.{i % 250}")
    assert len(auth_svc._pedidos_reset) <= teto, len(auth_svc._pedidos_reset)
    assert auth_svc.reset_bloqueado(vitima)


def test_entrada_vencida_e_purgada_ao_encher():
    run = uuid.uuid4().hex[:8]
    auth_svc._falhas.clear()
    # entrada vencida (fora da janela) nao ocupa lugar no teto
    auth_svc._falhas[f"conta:velha{run}@exemplo.com"] = [
        time.time() - auth_svc._JANELA_SEG - 60]
    for i in range(auth_svc._FALHAS_MAX_CHAVES):
        auth_svc.registrar_falha(f"s034{run}{i}@exemplo.com", "198.51.100.1")
    assert f"conta:velha{run}@exemplo.com" not in auth_svc._falhas
    assert len(auth_svc._falhas) <= auth_svc._FALHAS_MAX_CHAVES
