"""Lote S-073/S-074/S-075 (M-013): caractere quebrado na Lei seca.

Definicao do Mengao (17:23): exemplos "Titulo I - �Dos..." e
"VIII - �observancia"; pronto quando nenhum quebrado nas leis
amostradas e origem corrigida sem apagar grifos. Amostra ao vivo
17:45 (cf88/lc80/cdc) limpa, mas a origem tinha tres furos:
S-073 copia guardada so era tratada como vencida se o quebrado
estivesse nos 5000 primeiros caracteres; S-074 byte cp1252
indefinido virava quebrado na decodificacao; S-075 fonte que
devolvia texto quebrado era aceita sem tentar a fonte reserva.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services import lei_seca  # noqa: E402

QUEBRADO = "�"


# S-073: quebrado em qualquer posicao marca a copia como vencida
def test_s073_quebrado_alem_dos_5000():
    texto = "Art. 1o " + "x" * 6000 + " Titulo I - " + QUEBRADO + "Dos direitos"
    assert lei_seca.texto_quebrado(texto)
    assert not lei_seca.texto_quebrado("Art. 1o texto limpo")
    assert not lei_seca.texto_quebrado("")


def test_s073_main_usa_texto_quebrado_sem_corte():
    main = open(os.path.join(os.path.dirname(__file__), "..", "app", "main.py"),
                encoding="utf-8").read()
    assert QUEBRADO not in main.split("def legal_text")[1].split("def legal_refresh")[0]
    assert main.count("lei_seca.texto_quebrado(row.content)") == 2


# S-074: decodificacao nao fabrica caractere quebrado
def test_s074_cp1252_indefinido_nao_vira_quebrado():
    # 0x81/0x8d/0x8f/0x90/0x9d sao indefinidos no cp1252: com
    # errors="replace" cada um virava o caractere quebrado.
    raw = "Art. 5º – Título".encode("cp1252") + b" \x81\x8d\x9d fim"
    texto = lei_seca._decodificar(raw)
    assert QUEBRADO not in texto
    assert "Art. 5º – Título" in texto and "fim" in texto


def test_s074_utf8_e_cp1252_legitimos_iguais():
    assert lei_seca._decodificar("§ 1º ção".encode("utf-8")) == "§ 1º ção"
    assert lei_seca._decodificar("§ 1º ção".encode("cp1252")) == "§ 1º ção"


# S-075: fonte quebrada cai para a reserva; sem reserva limpa, nao perde a lei
def _html(corpo):
    return ("<html><body><p>" + corpo + "</p></body></html>").encode("utf-8")


def test_s075_fonte_quebrada_tenta_reserva(monkeypatch):
    quebrado = "Art. 1o " + "x" * 600 + " " + QUEBRADO + "Dos direitos"
    limpo = "Art. 1o " + "y" * 600 + " Dos direitos"
    respostas = {"https://fonte/principal": _html(quebrado),
                 "https://fonte/reserva": _html(limpo)}
    monkeypatch.setattr(lei_seca, "_baixar_bytes", lambda url: respostas[url])
    lei_seca.FONTES_RESERVA["teste-s075"] = ["https://fonte/reserva"]
    try:
        texto = lei_seca.fetch_law_text("https://fonte/principal", "", "teste-s075")
    finally:
        lei_seca.FONTES_RESERVA.pop("teste-s075", None)
    assert QUEBRADO not in texto and "Dos direitos" in texto


def test_s075_sem_reserva_limpa_mantem_o_que_veio(monkeypatch):
    quebrado = "Art. 1o " + "x" * 600 + " " + QUEBRADO + "Dos direitos"
    monkeypatch.setattr(lei_seca, "_baixar_bytes", lambda url: _html(quebrado))
    texto = lei_seca.fetch_law_text("https://fonte/principal", "", "sem-reserva")
    assert "Dos direitos" in texto
