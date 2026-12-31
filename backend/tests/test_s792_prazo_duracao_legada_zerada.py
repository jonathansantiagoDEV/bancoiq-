import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from datetime import datetime, timedelta
from app.models import Simulado
from app.services import simulado

INICIO = datetime(2026, 12, 31, 9, 0)

def prova(duracao, prazo_horas=10):
    return Simulado(owner_id="user:1", status="em_andamento",
                    iniciado_em=INICIO,
                    prazo_em=INICIO + timedelta(hours=prazo_horas),
                    duracao_segundos=duracao)

def test_duracao_zerada_ou_ausente_nao_libera_prazo_alem_do_teto():
    # duracao_efetiva ja trata 0/NULL/texto vazio como o padrao de
    # 3h (S-477/S-533), mas prazo_efetivo so capava o prazo gravado
    # se duracao_segundos fosse truthy: com duracao legada zerada e
    # prazo gravado +10h, a prova durava 10h (atual() so auto-
    # entregava no prazo gravado), apesar do restante exibido
    # capado em 3h.
    esperado = INICIO + timedelta(hours=3)
    for duracao in (0, None, ""):
        assert simulado.prazo_efetivo(prova(duracao)) == esperado, duracao

def test_prazo_legado_valido_continua_respeitado():
    # Guarda: formato antigo 3h30 mantem o prazo dele; prazo
    # gravado menor que o teto nao e esticado.
    assert simulado.prazo_efetivo(prova(3 * 3600 + 1800, 3.5)) == \
        INICIO + timedelta(hours=3, minutes=30)
    assert simulado.prazo_efetivo(prova(10800, 2)) == \
        INICIO + timedelta(hours=2)
    assert simulado.prazo_efetivo(prova(0, 2)) == \
        INICIO + timedelta(hours=2)
