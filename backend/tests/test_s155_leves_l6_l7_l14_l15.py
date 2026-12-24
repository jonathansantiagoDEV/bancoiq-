"""S-155 (reauditoria leves L6+L7+L14+L15).

L6: LEITURA_CACHE_MAX_MB invalida derrubava o processo no import de
leitura_voz (int() cru). Variavel invalida/ausente/<=0 volta ao
padrao de 60 MB; valor valido continua valendo, com teto sanidade.
L7: dataProva aceitava data inexistente (2027-02-31) e guardava a
string crua; agora data preenchida precisa ser data real AAAA-MM-DD
(senao 400 na rota de preferencias), vazia segue permitida.
L14: /leitura/ler devolvia Cache-Control public para audio gerado
de texto enviado pelo usuario; agora private, no-store.
L15: aceitar termos devolvia o ORM cru (concurso=None na resposta
mesmo com concurso cadastrado); agora devolve _usuario_out(user),
igual a /auth/eu e /auth/preferencias.
"""
import importlib
import os
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
MAIN_SRC = (APP / "main.py").read_text(encoding="utf-8")


def _leitura_com_env(valor):
    if valor is None:
        os.environ.pop("LEITURA_CACHE_MAX_MB", None)
    else:
        os.environ["LEITURA_CACHE_MAX_MB"] = valor
    from app.services import leitura_voz
    return importlib.reload(leitura_voz)


def test_l6_env_invalida_nao_derruba_import():
    try:
        for ruim in ("abc", "", "0", "-5", "1.5"):
            mod = _leitura_com_env(ruim)
            assert mod.CACHE_MAX_BYTES == 60 * 1024 * 1024, ruim
        assert _leitura_com_env(None).CACHE_MAX_BYTES == 60 * 1024 * 1024
        assert _leitura_com_env("120").CACHE_MAX_BYTES == 120 * 1024 * 1024
        # teto de sanidade: valor absurdo nao vira cache infinito
        assert _leitura_com_env("999999").CACHE_MAX_BYTES <= 10240 * 1024 * 1024
    finally:
        _leitura_com_env(None)


def test_l7_data_prova_precisa_ser_data_real():
    from app import main
    valida = main._data_prova_valida
    assert valida("") == ""
    assert valida("2027-02-28") == "2027-02-28"
    assert valida(" 2027-02-28 ") == "2027-02-28"
    for ruim in ("2027-02-31", "2027-13-01", "28/02/2027", "2027-2-8",
                 "amanha", "20270228"):
        try:
            valida(ruim)
        except Exception as exc:  # HTTPException 400 na rota
            assert getattr(exc, "status_code", None) == 400, ruim
        else:
            raise AssertionError(f"data invalida aceita: {ruim}")
    # a rota de preferencias usa o validador, nao a string crua
    assert "_data_prova_valida(c.get(\"dataProva\"))" in MAIN_SRC


def test_l14_audio_do_usuario_nao_e_publico():
    assert '"Cache-Control": "public' not in MAIN_SRC
    assert '"Cache-Control": "private, no-store"' in MAIN_SRC


def test_l15_aceitar_termos_devolve_usuario_completo():
    trecho = MAIN_SRC.split("def aceitar_termos", 1)[1].split("\n@app.", 1)[0]
    assert "return _usuario_out(user)" in trecho
    assert "return user" not in trecho
