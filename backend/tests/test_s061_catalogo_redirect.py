"""S-061: catalogo FCC nao pode seguir redirect sem validar o destino.

Antes: _baixar usava follow_redirects=True e so conferia r.url depois
da requisicao feita — um 302 de fonte oficial para rede interna ja era
buscado (SSRF). url_permitida tambem aceitava porta estranha e
usuario/senha embutidos na URL oficial.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import httpx  # noqa: E402

from app.services import catalogo  # noqa: E402


class _mock:
    """Troca httpx.Client do catalogo por um com MockTransport."""

    def __init__(self, handler):
        self.handler = handler
        self.original = httpx.Client

    def __enter__(self):
        original, handler = self.original, self.handler

        def fabrica(**kwargs):
            kwargs.pop("proxy", None)
            return original(transport=httpx.MockTransport(handler), **kwargs)

        catalogo.httpx.Client = fabrica
        return self

    def __exit__(self, *exc):
        catalogo.httpx.Client = self.original
        return False


def test_redirect_para_fora_da_allowlist_nao_e_buscado():
    pedidos = []

    def handler(request):
        pedidos.append(str(request.url))
        if "concursosfcc" in str(request.url):
            return httpx.Response(
                302, headers={"Location": "http://169.254.169.254/latest/meta-data/"})
        return httpx.Response(200, content=b"%PDF-interno")

    with _mock(handler):
        try:
            catalogo._baixar("https://www.concursosfcc.com.br/prova.pdf", espera_pdf=True)
            raise AssertionError("redirect p/ fora da allowlist nao levantou erro")
        except catalogo.DownloadOficialError:
            pass
    # So a URL oficial pode ter sido pedida; o destino do redirect, nao.
    assert pedidos == ["https://www.concursosfcc.com.br/prova.pdf"], pedidos


def test_redirect_entre_oficiais_continua_funcionando():
    pedidos = []

    def handler(request):
        pedidos.append(str(request.url))
        if request.url.host == "www.concursosfcc.com.br":
            return httpx.Response(
                302, headers={"Location": "https://cdn.concursosfcc.com.br/prova.pdf"})
        return httpx.Response(200, content=b"%PDF-1.7 prova oficial")

    with _mock(handler):
        total = catalogo._baixar(
            "https://www.concursosfcc.com.br/prova.pdf", espera_pdf=True)
    assert total == len(b"%PDF-1.7 prova oficial"), total
    assert len(pedidos) == 2, pedidos


def test_redirect_em_cadeia_tem_teto():
    pedidos = []

    def handler(request):
        pedidos.append(str(request.url))
        n = int(request.url.params.get("n", "0"))
        return httpx.Response(
            302, headers={"Location": f"https://www.concursosfcc.com.br/p.pdf?n={n + 1}"})

    with _mock(handler):
        try:
            catalogo._baixar("https://www.concursosfcc.com.br/p.pdf?n=0", espera_pdf=True)
            raise AssertionError("cadeia de redirect sem teto nao levantou erro")
        except catalogo.DownloadOficialError:
            pass
    assert len(pedidos) <= 6, pedidos


def test_url_permitida_recusa_porta_estranha_e_userinfo():
    assert catalogo.url_permitida("https://www.concursosfcc.com.br/prova.pdf")
    assert catalogo.url_permitida("https://www.concursosfcc.com.br:443/prova.pdf")
    assert not catalogo.url_permitida("https://www.concursosfcc.com.br:8443/prova.pdf")
    assert not catalogo.url_permitida(
        "https://usuario:senha@www.concursosfcc.com.br/prova.pdf")
    assert not catalogo.url_permitida("http://www.concursosfcc.com.br/prova.pdf")


if __name__ == "__main__":
    test_redirect_para_fora_da_allowlist_nao_e_buscado()
    test_redirect_entre_oficiais_continua_funcionando()
    test_redirect_em_cadeia_tem_teto()
    test_url_permitida_recusa_porta_estranha_e_userinfo()
    print("S-061 ok")
