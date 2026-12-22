"""ECA cortado no art. 8º-A (print do John, busca 98/101/103/112 vazia):
a cópia guardada sem o artigo final é tratada como incompleta e baixa
de novo; a retomada do download nunca mistura gzip com identity."""
import gzip
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services import lei_seca  # noqa: E402


def test_eca_tem_marcador_do_artigo_final():
    entry = lei_seca.find_entry("eca")
    # vigência é o art. 266; o art. 267 revoga (marcador antigo nunca existia)
    assert entry["marker"] == "Art. 267. Revogam-se"
    cortada = "Art. 1º texto\nArt. 8º-A. Semana Nacional...\nArt. 267."
    assert not lei_seca.marker_present(entry["marker"], cortada)
    # grafia da ENFAM (espaço antes do ponto) também passa
    assert lei_seca.marker_present(entry["marker"], "Art. 267 . Revogam-se as Leis")
    assert lei_seca.FONTES_RESERVA["eca"][0].endswith("l8069compilado.htm")
    assert all(lei_seca.host_ok(u) for u in lei_seca.FONTES_RESERVA["eca"])


def test_normas_pb_tem_fonte_oficial_fixa_e_marcador():
    for key in ("cepb", "lc205-2024-pb", "lc58-2003-pb"):
        entry = lei_seca.find_entry(key)
        assert entry["url"] and lei_seca.host_ok(entry["url"]), key
        assert entry["marker"], key


def test_fetch_recusa_texto_sem_marcador(monkeypatch):
    monkeypatch.setattr(lei_seca, "_baixar_bytes",
                        lambda url: b"<p>Art. 1\xc2\xba " + b"x" * 600 + b"</p>")
    try:
        lei_seca.fetch_law_text("https://www.planalto.gov.br/ccivil_03/leis/l8069.htm",
                                "Art. 267", "eca")
        raise AssertionError("devia recusar texto cortado")
    except ValueError as exc:
        assert "Art. 267" in str(exc)


class _Resp:
    def __init__(self, corpo, headers, status=200):
        self._corpo, self.headers, self.status = corpo, headers, status
        self._pos = 0

    def read(self, n=-1):
        if self._pos >= len(self._corpo):
            return b""
        bloco = self._corpo[self._pos:self._pos + (n if n > 0 else len(self._corpo))]
        self._pos += len(bloco)
        return bloco

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_retomada_nao_mistura_gzip_com_identity(monkeypatch):
    inteiro = ("Art. 98. medidas\nArt. 267. vigência\n" * 40).encode()
    comprimido = gzip.compress(inteiro)
    chamadas = []

    def abrir(req, timeout=20):
        chamadas.append(req.headers.get("Accept-encoding"))
        rng = req.headers.get("Range")
        if not rng:  # primeira: corta no meio (sem Content-Length total batendo)
            return _Resp(comprimido[:20],
                         {"Content-Encoding": "gzip",
                          "Content-Length": str(len(comprimido))})
        inicio = int(rng.split("=")[1].rstrip("-"))
        return _Resp(comprimido[inicio:],
                     {"Content-Encoding": "gzip",
                      "Content-Range": f"bytes {inicio}-{len(comprimido)-1}/{len(comprimido)}"},
                     status=206)

    monkeypatch.setattr(lei_seca, "_abrir_url", abrir)
    monkeypatch.setattr(lei_seca.time, "sleep", lambda s: None)
    assert lei_seca._baixar_bytes(
        "https://www.planalto.gov.br/ccivil_03/leis/l8069.htm") == inteiro
    assert set(chamadas) == {"gzip"}  # nunca alterna para identity


def test_espaco_depois_da_virgula_nao_quebra_busca():
    """John: "98, 101, 103, 112" com espaço depois da vírgula."""
    from app.services import questoes_geradas
    texto = "\n".join([
        "Art. 98. As medidas de proteção são aplicáveis.",
        "Art. 101. Verificada qualquer das hipóteses do art. 98.",
        "Art. 103. As medidas são aplicáveis isolada ou cumulativamente.",
        "Art. 112. Verificada a prática de ato infracional.",
        "Art. 266. Esta Lei entra em vigor noventa dias após sua publicação.",
        "Art. 267. Revogam-se as Leis anteriores.",
    ])
    for busca in ("98,101,103,112", "98, 101, 103, 112",
                  "98 , 101 , 103 , 112", "2º–6º, 98, 101, 103, 112"):
        trecho, rotulos, faltantes = questoes_geradas.extract_selected(texto, busca)
        assert faltantes == ([f"art. {n}º" for n in range(2, 7)]
                             if busca.startswith("2") else []), (busca, faltantes)
        for n in (98, 101, 103, 112):
            assert f"Art. {n}." in trecho, (busca, n)
