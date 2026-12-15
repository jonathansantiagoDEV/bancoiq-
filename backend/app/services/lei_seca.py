"""Catálogo da lei seca por assunto do edital (DPE-PB, Técnico A01, FCC) e leitor do texto oficial.

O texto NÃO é digitado aqui: é baixado da fonte oficial (Planalto) pelo servidor, guardado no banco
e atualizado sob demanda. Assim a lei seca é sempre a versão compilada vigente no site oficial.
Normas estaduais (PB) não têm URL fixa aqui: use PUT /lei-seca/{key} para informar o link ou colar o texto.
"""
import re
import urllib.request
from bs4 import BeautifulSoup

P = "https://www.planalto.gov.br/ccivil_03"

# (key, título, url ou None, observação)
def L(key, title, url=None, note=""):
    return {"key": key, "title": title, "url": url, "note": note}

CATALOG = [
    {"group": "Conhecimentos Gerais", "subject": "Legislação da Defensoria", "topics": [
        {**L("cf88", "Constituição Federal de 1988 (arts. 5º, 37 e 134 – texto integral)", f"{P}/constituicao/constituicao.htm", "Edital cobra arts. 5º, 37 e 134; o texto integral serve também para Direito Constitucional e ADCT."), "marker": "Art. 250"},
        L("lc80-1994", "Lei Complementar nº 80/1994 (Lei Orgânica Nacional da Defensoria Pública)", f"{P}/leis/lcp/lcp80.htm"),
        L("ec45-2004", "Emenda Constitucional nº 45/2004", f"{P}/constituicao/emendas/emc/emc45.htm"),
        L("ec80-2014", "Emenda Constitucional nº 80/2014", f"{P}/constituicao/emendas/emc/emc80.htm"),
        L("cepb", "Constituição do Estado da Paraíba (dispositivos sobre a DPE-PB)", None, "Cole o link oficial (Assembleia Legislativa da PB) ou o texto."),
        L("lc205-2024-pb", "Lei Complementar nº 205/2024 (Paraíba)", None, "Cole o link oficial ou o texto."),
        L("lc58-2003-pb", "Lei Complementar nº 58/2003 (Paraíba)", None, "Cole o link oficial ou o texto."),
    ]},
    {"group": "Conhecimentos Específicos", "subject": "Administração Pública aplicada às Defensorias", "topics": [
        L("lai", "Lei nº 12.527/2011 – Lei de Acesso à Informação", f"{P}/_ato2011-2014/2011/lei/l12527.htm"),
        L("lgpd", "Lei nº 13.709/2018 – LGPD", f"{P}/_ato2015-2018/2018/lei/l13709.htm"),
        L("l13460", "Lei nº 13.460/2017 – Direitos do usuário do serviço público", f"{P}/_ato2015-2018/2017/lei/l13460.htm"),
    ]},
    {"group": "Conhecimentos Específicos", "subject": "Direito do Consumidor", "topics": [
        L("cdc", "Lei nº 8.078/1990 – Código de Defesa do Consumidor", f"{P}/leis/l8078compilado.htm"),
    ]},
    {"group": "Conhecimentos Específicos", "subject": "Direito Constitucional", "topics": [
        {**L("cf88-b", "Constituição Federal de 1988 (inclui ADCT)", f"{P}/constituicao/constituicao.htm"), "marker": "Art. 250"},
    ]},
    {"group": "Conhecimentos Específicos", "subject": "Direito Administrativo", "topics": [
        L("l14133", "Lei nº 14.133/2021 – Licitações e Contratos", f"{P}/_ato2019-2022/2021/lei/L14133.htm"),
        L("l8429", "Lei nº 8.429/1992 – Improbidade Administrativa", f"{P}/leis/l8429.htm"),
    ]},
    {"group": "Conhecimentos Específicos", "subject": "Direitos Humanos", "topics": [
        L("d678", "Decreto nº 678/1992 – Convenção Americana de Direitos Humanos (Pacto de São José)", f"{P}/decreto/d0678.htm"),
    ]},
    {"group": "Conhecimentos Específicos", "subject": "Criança e Adolescente, Idoso, Pessoa com Deficiência, Mulher e Pop. em Situação de Rua", "topics": [
        L("eca", "Lei nº 8.069/1990 – ECA", f"{P}/leis/l8069.htm"),
        L("sinase", "Lei nº 12.594/2012 – SINASE", f"{P}/_ato2011-2014/2012/lei/l12594.htm"),
        L("pni", "Lei nº 8.842/1994 – Política Nacional do Idoso", f"{P}/leis/l8842.htm"),
        L("idoso", "Lei nº 10.741/2003 – Estatuto da Pessoa Idosa", f"{P}/leis/2003/l10.741.htm"),
        L("l7853", "Lei nº 7.853/1989 – Apoio às pessoas com deficiência", f"{P}/leis/l7853.htm"),
        L("epd", "Lei nº 13.146/2015 – Estatuto da Pessoa com Deficiência", f"{P}/_ato2015-2018/2015/lei/l13146.htm"),
        L("mdp", "Lei nº 11.340/2006 – Lei Maria da Penha", f"{P}/_ato2004-2006/2006/lei/l11340.htm"),
        L("l12845", "Lei nº 12.845/2013 – Atendimento a vítimas de violência sexual", f"{P}/_ato2011-2014/2013/lei/l12845.htm"),
        L("d7053", "Decreto nº 7.053/2009 – Política Nacional para a População em Situação de Rua", f"{P}/_ato2007-2010/2009/decreto/d7053.htm"),
    ]},
]

def find_entry(key: str):
    for g in CATALOG:
        for t in g["topics"]:
            if t["key"] == key:
                return t
    return None

ALLOWED_HOSTS = ("planalto.gov.br", "al.pb.gov.br", "pb.gov.br", "defensoria.pb.def.br", "stf.jus.br", "senado.leg.br", "camara.leg.br")

def host_ok(url: str) -> bool:
    m = re.match(r"^https://([^/]+)/", url or "")
    return bool(m) and any(m.group(1) == h or m.group(1).endswith("." + h) for h in ALLOWED_HOSTS)

def download(url: str) -> str:
    if not host_ok(url):
        raise ValueError("Endereço não permitido (use um site oficial https).")
    last_exc = None
    for _ in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (DPE-PB-Questoes)"})
            with urllib.request.urlopen(req, timeout=60) as r:
                expected = r.headers.get("Content-Length")
                # read() sem tamanho: se a conexão cair no meio, levanta IncompleteRead
                # em vez de devolver um texto cortado em silêncio (foi o que cortou a CF no art. 24).
                raw = r.read()
            if expected and len(raw) < int(expected):
                raise ValueError(f"Download incompleto ({len(raw)} de {expected} bytes).")
            if len(raw) > 30 * 1024 * 1024:
                raise ValueError("Arquivo grande demais.")
            break
        except Exception as exc:  # rede instável: tenta de novo antes de desistir
            last_exc = exc
    else:
        raise ValueError(f"Não consegui baixar o texto completo: {last_exc}")
    # algumas páginas do Planalto vêm em UTF-16 (ex.: Lei Maria da Penha);
    # decodificar como utf-8 não levanta erro, só gera lixo — detecta pelo BOM/nulos
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff") or raw[:2000].count(b"\x00") > 100:
        return raw.decode("utf-16", errors="replace")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")

def html_to_text(html: str) -> str:
    """Converte a página do Planalto em texto corrido. Remove trechos revogados (tachados)."""
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    for tag in soup.find_all(["strike", "s", "del"]):
        tag.decompose()
    for br in soup.find_all("br"):
        br.replace_with("\n")
    blocks = soup.find_all(["p", "h1", "h2", "h3", "h4", "li", "div", "td"])
    lines, seen_nested = [], set()
    for b in blocks:
        # evita duplicar: só pega blocos que não contêm outros blocos
        if b.find(["p", "h1", "h2", "h3", "h4", "li", "div", "table"]):
            continue
        for part in b.get_text(" ").split("\n"):
            txt = re.sub(r"\s+", " ", part.replace("\xa0", " ")).strip()
            if txt:
                lines.append(txt)
    if not lines:
        lines = [re.sub(r"\s+", " ", l).strip() for l in soup.get_text("\n").split("\n") if l.strip()]
    # remove linhas consecutivas repetidas
    out = []
    for l in lines:
        if not out or out[-1] != l:
            out.append(l)
    return "\n".join(out)

def fetch_law_text(url: str, marker: str = "") -> str:
    text = html_to_text(download(url))
    if len(text) < 500:
        raise ValueError("O texto baixado veio vazio ou curto demais; confira o endereço.")
    if marker and marker not in text:
        raise ValueError(f"O texto baixado veio incompleto (não achei '{marker}'); tente atualizar de novo.")
    return text
