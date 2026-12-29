"""S-474: atualizadoEm fracionario (123.9) derrubava o lote
inteiro de sincronia com 422.

Mesma filosofia do S-184/S-300: atualizadoEm e carimbo de
sincronia, item corrompido nao pode recusar o PUT /estado (nem
o /cronometro) todo e prender o front em loop de retry. O
_cortar_atualizado_em ja cortava absurdo/NaN/inf, mas devolvia
o float fracionario cru e o pydantic recusava o campo int.
Fracionario trunca para o ms inteiro; o resto nao muda.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.schemas import CronometroIn, EstadoIn, EstadoItemIn  # noqa: E402


def test_estado_item_fracionario_trunca():
    assert EstadoItemIn(valor=1, atualizadoEm=123.9).atualizadoEm == 123
    assert EstadoItemIn(valor=1, atualizadoEm=-0.5).atualizadoEm == 0


def test_cronometro_fracionario_trunca():
    assert CronometroIn(estado=None, atualizadoEm=999.99).atualizadoEm == 999


def test_lote_estado_com_item_fracionario_nao_recusa():
    lote = EstadoIn(itens={
        "bancoiq_bom": {"valor": 1, "atualizadoEm": 1000},
        "bancoiq_quebrado": {"valor": 2, "atualizadoEm": 2000.7},
    })
    assert lote.itens["bancoiq_bom"].atualizadoEm == 1000
    assert lote.itens["bancoiq_quebrado"].atualizadoEm == 2000


def test_inteiro_e_absurdo_seguem_iguais():
    assert EstadoItemIn(atualizadoEm=42).atualizadoEm == 42
    assert EstadoItemIn(atualizadoEm=10 ** 20).atualizadoEm == 253402300799999
    assert EstadoItemIn(atualizadoEm=True).atualizadoEm == 0


if __name__ == "__main__":
    test_estado_item_fracionario_trunca()
    test_cronometro_fracionario_trunca()
    test_lote_estado_com_item_fracionario_nao_recusa()
    test_inteiro_e_absurdo_seguem_iguais()
    print("S-474 OK")
