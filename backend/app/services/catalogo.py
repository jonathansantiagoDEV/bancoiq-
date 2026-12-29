"""Catálogo de provas oficiais FCC com importação sob demanda.

O John pediu captura automática dentro do site, não pacote de arquivos para
importar na mão. O desenho honesto disso:

- O índice é CURADO (``data/catalogo-provas-fcc.json``): provas oficiais
  públicas da FCC relevantes ao edital, com URLs oficiais verificadas.
  Não é busca infinita na internet nem raspagem de site de questões
  (PCI/QConcursos/TecConcursos ficam fora, sempre).
- Ao tocar em "Importar prova", o servidor baixa a prova e a página de
  gabarito das URLs oficiais do índice (allowlist de domínios oficiais,
  timeout, tamanho máximo, user-agent honesto) para confirmar que a fonte
  oficial está no ar e é PDF de verdade.
- A incorporação ao acervo usa a versão PREPARADA da mesma prova oficial,
  embutida em ``data/provas/``: só as questões das disciplinas do edital,
  sem anuladas, com o gabarito oficial já vinculado questão a questão.
  Importar o PDF oficial cru traria também matemática, informática,
  legislação interna do órgão etc. e dependeria de casar a tabela de
  gabaritos da FCC por ordem — exatamente o tipo de vínculo que já
  gravou gabarito errado neste projeto. A versão preparada é auditável
  (JSONs no pacote de reserva) e entra pelo mesmo pipeline de importação,
  com deduplicação por arquivo e por questão.
- Se o download oficial falhar, nada é importado e o erro é amigável:
  não existe fonte alternativa não-oficial.
"""
import json
import os
import time
import unicodedata
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
CATALOGO_PATH = DATA_DIR / "catalogo-provas-fcc.json"
PROVAS_DIR = DATA_DIR / "provas"

# Só domínios oficiais: a banca e órgãos públicos brasileiros.
DOMINIOS_PERMITIDOS = ("concursosfcc.com.br",)
SUFIXOS_PERMITIDOS = (".gov.br", ".jus.br", ".def.br", ".mp.br", ".leg.br")

USER_AGENT = "Editalize/1.0 (estudo pessoal DPE-PB; provas oficiais FCC)"
TIMEOUT_S = 45
# S-171 (L13): teto TOTAL do download; o timeout httpx e por leitura,
# servidor pingando bytes segurava a thread sem fim.
TIMEOUT_TOTAL_S = 120
MAX_DOWNLOAD_MB = 25


def _texto(valor) -> str:
    # S-208: campo nao-texto do catalogo (lista/dict) vale vazio, nunca
    # o repr "['...']" que str() produzia; ano inteiro continua valendo.
    if isinstance(valor, str):
        return valor
    if isinstance(valor, int) and not isinstance(valor, bool):
        return str(valor)
    return ""


def url_permitida(url: str) -> bool:
    """Allowlist estrita: https + domínio oficial da banca ou do órgão,
    sem usuário/senha embutidos e sem porta estranha (S-061)."""
    if not isinstance(url, str):
        return False
    try:
        p = urlparse(url or "")
        porta = p.port
    except ValueError:
        return False
    if p.scheme != "https" or not p.hostname or p.username or p.password:
        return False
    if porta not in (None, 443):
        return False
    host = p.hostname.lower().rstrip(".")
    if host in DOMINIOS_PERMITIDOS or any(host.endswith("." + d) for d in DOMINIOS_PERMITIDOS):
        return True
    return any(host.endswith(s) for s in SUFIXOS_PERMITIDOS)


def carregar_catalogo() -> list[dict]:
    try:
        dados = json.loads(CATALOGO_PATH.read_text(encoding="utf-8"))
        provas = dados.get("provas", []) if isinstance(dados, dict) else []
    except Exception:
        return []
    if not isinstance(provas, list):
        return []
    # Defesa em profundidade: item malformado ou com URL fora da
    # allowlist nem aparece (S-171 L13: item nao-dict quebrava a rota).
    saida = []
    ids_vistos: set = set()
    for p in provas:
        if not (isinstance(p, dict)
                and url_permitida(p.get("url_prova", ""))
                and url_permitida(p.get("url_gabarito", ""))):
            continue
        # S-502: id repetido (edicao manual do JSON) duplicava o
        # item na lista e a 2a copia era inalcancavel (buscar_prova
        # devolve a 1a): importar pelo duplicado trazia outra
        # prova. Fica a primeira valida, padrao S-478.
        pid = p.get("id")
        if isinstance(pid, str) and pid:
            if pid in ids_vistos:
                continue
            ids_vistos.add(pid)
        # S-423: ano em texto ("2024", edicao manual do JSON) ou
        # ausente/quebrado derrubava a lista (sorted int+str /
        # KeyError). Normaliza na carga: digitos viram int, o
        # resto vira None (sem ano), item continua aparecendo.
        ano = p.get("ano")
        if isinstance(ano, bool) or not isinstance(ano, (int, str)):
            ano = None
        elif isinstance(ano, str):
            # S-476: "²".isdigit() e True mas int("²") levanta (e
            # texto gigante estoura o limite de digitos do int):
            # so digito ASCII curto vira ano, resto vale None.
            texto_ano = ano.strip()
            ano = int(texto_ano) if texto_ano.isascii() \
                and texto_ano.isdigit() and len(texto_ano) <= 10 else None
        saida.append({**p, "ano": ano})
    return saida


def buscar_prova(prova_id: str) -> dict | None:
    for p in carregar_catalogo():
        if p.get("id") == prova_id:
            return p
    return None


def _sem_acento(valor: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", valor or "")
                   if not unicodedata.combining(c)).lower()


def filtrar(provas: list[dict], q: str = "", nivel: str = "", ano: str = "") -> list[dict]:
    termos = [t for t in _sem_acento(q).split() if t]
    saida = []
    for p in provas:
        if not isinstance(p, dict):
            continue
        if nivel and p.get("nivel") != nivel:
            continue
        if ano and _texto(p.get("ano")) != _texto(ano):
            continue
        if termos:
            brutas = p.get("disciplinas", [])
            disciplinas = " ".join(
                _texto(d.get("nome", "")) for d in brutas if isinstance(d, dict)
            ) if isinstance(brutas, list) else ""
            texto = _sem_acento(" ".join([
                _texto(p.get("banca", "")), _texto(p.get("ano", "")),
                _texto(p.get("orgao", "")), _texto(p.get("cargo", "")),
                _texto(p.get("nivel", "")), disciplinas]))
            if not all(t in texto for t in termos):
                continue
        saida.append(p)
    return saida


class DownloadOficialError(Exception):
    """Falha ao buscar a prova na fonte oficial (mensagem pronta p/ o John)."""


def _baixar(url: str, *, espera_pdf: bool) -> int:
    """Valida a fonte oficial em fluxo e devolve só o tamanho baixado."""
    if not url_permitida(url):
        raise DownloadOficialError(
            "Esta prova aponta para um endereço fora da lista de fontes oficiais "
            "permitidas, então não vou buscar. Avise para o catálogo ser corrigido.")
    limite = MAX_DOWNLOAD_MB * 1024 * 1024
    prazo = time.monotonic() + TIMEOUT_TOTAL_S
    inicio, total = b"", 0
    try:
        # Proxy válido do ambiente é usado explicitamente; trust_env=False
        # evita que variável malformada (ex.: NO_PROXY com colchete) quebre
        # a busca oficial. Sem proxy, a conexão é direta (caso do Render).
        proxy = (os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
                 or os.environ.get("HTTP_PROXY") or os.environ.get("http_proxy") or "")
        if proxy and any(c in proxy for c in "[] "):
            proxy = ""
        # S-061: redirect manual, validando cada destino ANTES de seguir.
        # follow_redirects=True buscava o destino e só depois conferia
        # r.url — um 302 para rede interna já tinha sido pedido (SSRF).
        with httpx.Client(timeout=TIMEOUT_S, follow_redirects=False, trust_env=False,
                          proxy=proxy or None,
                          headers={"User-Agent": USER_AGENT}) as client:
            atual = url
            for _salto in range(6):
                if time.monotonic() > prazo:
                    raise DownloadOficialError(
                        "O site oficial demorou demais para entregar o "
                        "arquivo (tempo total esgotado); nada foi "
                        "importado. Tente de novo mais tarde.")
                with client.stream("GET", atual) as r:
                    if r.status_code in (301, 302, 303, 307, 308):
                        destino = urljoin(atual, r.headers.get("location", ""))
                        if not url_permitida(destino):
                            raise DownloadOficialError(
                                "O site oficial redirecionou para um endereço não "
                                "permitido; nada foi importado.")
                        atual = destino
                        continue
                    if r.status_code != 200:
                        raise DownloadOficialError(
                            f"O site oficial respondeu {r.status_code} ao buscar a prova. "
                            "Ela pode ter saído do ar; tente de novo mais tarde.")
                    # Fluxo com descarte: a validação só precisa do tamanho e
                    # dos primeiros bytes. Antes os PDFs inteiros (prova +
                    # gabarito, até 25 MB cada) ficavam residentes na RAM do
                    # Render (512 MB) só para serem medidos e jogados fora.
                    for chunk in r.iter_bytes(64 * 1024):
                        if time.monotonic() > prazo:
                            raise DownloadOficialError(
                                "O site oficial demorou demais para entregar "
                                "o arquivo (tempo total esgotado); nada foi "
                                "importado. Tente de novo mais tarde.")
                        if len(inicio) < 64:
                            inicio = (inicio + chunk)[:64]
                        total += len(chunk)
                        if total > limite:
                            raise DownloadOficialError(
                                f"O arquivo oficial passou de {MAX_DOWNLOAD_MB} MB; "
                                "nada foi importado.")
                    break
            else:
                raise DownloadOficialError(
                    "O site oficial redirecionou vezes demais; nada foi importado.")
    except (httpx.HTTPError, httpx.InvalidURL):
        raise DownloadOficialError(
            "Não consegui falar com o site oficial da FCC agora (rede ou site fora do ar). "
            "Nada foi importado; tente de novo em alguns minutos.")
    if espera_pdf and not _eh_pdf(inicio):
        raise DownloadOficialError(
            "O endereço oficial não devolveu um PDF de prova (pode ter mudado de lugar). "
            "Nada foi importado.")
    if not total:
        raise DownloadOficialError("O site oficial devolveu um arquivo vazio; nada foi importado.")
    return total


def baixar_oficial(prova: dict) -> dict:
    """Baixa prova + gabarito das URLs oficiais para validar a fonte ao vivo.

    Devolve tamanhos baixados. Levanta DownloadOficialError com mensagem
    amigável se qualquer parte falhar — nesse caso nada é importado.
    """
    pdf = _baixar(prova["url_prova"], espera_pdf=True)
    gab = _baixar(prova["url_gabarito"], espera_pdf=False)
    return {"prova_bytes": pdf, "gabarito_bytes": gab}


def _eh_pdf(inicio: bytes) -> bool:
    # S-292: PDF oficial com BOM/espaco antes do cabecalho e PDF de
    # verdade; HTML citando %PDF no meio nao e.
    return (inicio or b"").lstrip(b"\xef\xbb\xbf \t\r\n").startswith(b"%PDF-")


def arquivo_preparado(prova: dict) -> Path:
    # S-208: nao-texto vale vazio (arquivo ausente, erro amigavel da
    # rota), nao TypeError cru depois do download oficial.
    # S-292: separador Windows ("..\\prova.json") nao era cortado
    # no Linux e o preparado existente nao era achado; "."/".."
    # apontavam p/ a pasta/pai. Contencao S-208 mantida: so o
    # nome final, sempre dentro de provas.
    nome = Path(_texto(prova.get("arquivo_preparado", ""))
                .strip().replace("\\", "/")).name
    if nome in ("", ".", ".."):
        return PROVAS_DIR  # contrato S-208: ausente, erro amigavel
    return PROVAS_DIR / nome
