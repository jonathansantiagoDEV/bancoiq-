"""Lote S-122/S-123 (medios M19/M6, reauditoria 2026-12-23).

S-122 M19: mapear edital cortava o texto em MAX_CHARS sem avisar
(main truncava antes e _chunks tambem) — materias do fim do edital
sumiam em silencio e a pessoa achava que mapeou tudo.
S-123 M6: exportacao LGPD montava a conta inteira em memoria
(.all() de 15 tabelas + dict + json.dumps indentado = 3 copias);
agora sai em fluxo (StreamingResponse, yield_per) no mesmo formato.
"""
import inspect
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.services import edital_verticalizado as ev
from app import lgpd


def test_s122_corte_avisa_total_e_lido():
    texto = ("Lingua Portuguesa: crase; concordancia. " * 6000)
    assert len(texto) > ev.MAX_CHARS
    orig_avail, orig_call = ev.ai_extract.available, ev.ai_extract.call_with_system
    ev.ai_extract.available = lambda: True
    ev.ai_extract.call_with_system = lambda *a, **k: {
        "concurso": {}, "blocos": [{"nome": "Edital", "materias": [
            {"nome": "Lingua Portuguesa",
             "trecho": "Lingua Portuguesa: crase",
             "topicos": [{"nome": "crase", "trecho": "crase"}]}]}]}
    try:
        r = ev.mapear(texto)
    finally:
        ev.ai_extract.available, ev.ai_extract.call_with_system = orig_avail, orig_call
    avisos = " ".join(r["avisos"])
    assert str(ev.MAX_CHARS) in avisos and str(len(texto.strip())) in avisos, r["avisos"]


def test_s122_sem_corte_sem_aviso_de_corte():
    texto = "Lingua Portuguesa: crase; concordancia verbal. " * 10
    orig_avail, orig_call = ev.ai_extract.available, ev.ai_extract.call_with_system
    ev.ai_extract.available = lambda: True
    ev.ai_extract.call_with_system = lambda *a, **k: {
        "concurso": {}, "blocos": [{"nome": "Edital", "materias": [
            {"nome": "Lingua Portuguesa",
             "trecho": "Lingua Portuguesa: crase",
             "topicos": [{"nome": "crase", "trecho": "crase"}]}]}]}
    try:
        r = ev.mapear(texto)
    finally:
        ev.ai_extract.available, ev.ai_extract.call_with_system = orig_avail, orig_call
    assert not any("primeiros" in a for a in r["avisos"]), r["avisos"]


def test_s123_exportacao_em_fluxo_sem_montar_tudo():
    fonte = inspect.getsource(lgpd.exportar_meus_dados)
    assert "StreamingResponse" in fonte, "exportacao nao sai em fluxo"
    assert "yield_per" in inspect.getsource(lgpd), "sem leitura em lotes"
    assert "indent=2" not in fonte, "json indentado inteiro em memoria"


if __name__ == "__main__":
    test_s122_corte_avisa_total_e_lido()
    test_s122_sem_corte_sem_aviso_de_corte()
    test_s123_exportacao_em_fluxo_sem_montar_tudo()
    print("ok s122 s123")
