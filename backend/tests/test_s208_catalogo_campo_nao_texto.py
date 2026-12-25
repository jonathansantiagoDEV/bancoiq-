"""S-208 varredura 2026-12-24: campo nao-texto no catalogo de provas.

Item do catalogo curado com url_prova/url_gabarito em lista derrubava
carregar_catalogo inteiro com TypeError (urlparse nao aceita lista) --
a lista de provas oficiais sumia por um item malformado. Idem
arquivo_preparado em lista: Path(lista) TypeError cru na importacao,
depois do download oficial, em vez do erro amigavel de arquivo
ausente que a rota ja tem. E filtrar convertia campo nao-texto com
str(): orgao=["Defensoria"] casava a busca pelo repr da lista.
Campo nao-texto vale vazio/fora da allowlist, como em
S-196/S-202/S-204/S-205/S-207; ano inteiro continua valendo.
"""
import os
import sys
import types

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# catalogo importa httpx (so usado no download); as funcoes puras
# testadas aqui nao precisam dele nem da rede.
if "httpx" not in sys.modules:
    try:
        import httpx  # noqa: F401
    except ModuleNotFoundError:
        _stub = types.ModuleType("httpx")
        _stub.Client = object
        _stub.HTTPError = type("HTTPError", (Exception,), {})
        _stub.InvalidURL = type("InvalidURL", (Exception,), {})
        sys.modules["httpx"] = _stub

from app.services import catalogo as C  # noqa: E402


def test_url_nao_texto_fora_da_allowlist():
    assert C.url_permitida(["https://concursosfcc.com.br/prova.pdf"]) is False
    assert C.url_permitida({"url": "https://x.gov.br/a.pdf"}) is False
    assert C.url_permitida(2023) is False
    assert C.url_permitida("https://concursosfcc.com.br/prova.pdf") is True


def test_arquivo_preparado_nao_texto_vira_ausente():
    caminho = C.arquivo_preparado({"arquivo_preparado": ["prova.json"]})
    assert caminho == C.PROVAS_DIR
    assert not caminho.is_file()
    bom = C.arquivo_preparado({"arquivo_preparado": "../prova.json"})
    assert bom == C.PROVAS_DIR / "prova.json"


def test_filtrar_nao_casa_repr_de_campo_nao_texto():
    provas = [
        {"id": "a", "banca": "FCC", "ano": 2023, "orgao": ["Defensoria"],
         "cargo": "Tecnico", "nivel": "medio",
         "disciplinas": [{"nome": ["Portugues"]}]},
        {"id": "b", "banca": "FCC", "ano": 2023, "orgao": "Defensoria",
         "cargo": "Tecnico", "nivel": "medio",
         "disciplinas": [{"nome": "Portugues"}]},
    ]
    assert [p["id"] for p in C.filtrar(provas, q="defensoria")] == ["b"]
    assert [p["id"] for p in C.filtrar(provas, q="portugues")] == ["b"]
    # ano inteiro e filtro de nivel seguem valendo para os dois
    assert [p["id"] for p in C.filtrar(provas, ano="2023")] == ["a", "b"]
    assert [p["id"] for p in C.filtrar(provas, q="2023")] == ["a", "b"]


def test_catalogo_real_intacto():
    provas = C.carregar_catalogo()
    assert len(provas) == 23
    assert all(C.arquivo_preparado(p).parent == C.PROVAS_DIR for p in provas)
