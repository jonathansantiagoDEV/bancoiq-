"""Catálogo da lei seca por assunto do edital (DPE-PB, Técnico A01, FCC) e leitor do texto oficial.

O texto NÃO é digitado aqui: é baixado da fonte oficial (Planalto) pelo servidor, guardado no banco
e atualizado sob demanda. Assim a lei seca é sempre a versão compilada vigente no site oficial.
Normas estaduais (PB) têm URL oficial fixa abaixo (ALPB/SAPL/TCE-PB); PUT /lei-seca/{key} continua disponível ao dono.
"""
import gzip
import codecs
import os
import re
import time
import urllib.error
import urllib.request
from bs4 import BeautifulSoup, Comment, NavigableString

P = "https://www.planalto.gov.br/ccivil_03"

# (key, título, url ou None, observação)
def L(key, title, url=None, note=""):
    return {"key": key, "title": title, "url": url, "note": note}

CATALOG = [
    {"group": "Conhecimentos Gerais", "subject": "Legislação da Defensoria", "topics": [
        {**L("cf88", "Constituição Federal de 1988 (arts. 5º, 37 e 134 – texto integral)", f"{P}/constituicao/constituicao.htm", "Edital cobra arts. 5º, 37 e 134; o texto integral serve também para Direito Constitucional e ADCT."), "marker": "Art. 137. Os saldos financeiros"},
        {**L("lc80-1994", "Lei Complementar nº 80/1994 (Lei Orgânica Nacional da Defensoria Pública)", f"{P}/leis/lcp/lcp80.htm"), "marker": "Art. 149. Revogam"},
        {**L("ec45-2004", "Emenda Constitucional nº 45/2004", f"{P}/constituicao/emendas/emc/emc45.htm"), "marker": "Art. 10"},
        {**L("ec80-2014", "Emenda Constitucional nº 80/2014", f"{P}/constituicao/emendas/emc/emc80.htm"), "marker": "Art. 3"},
        {**L("cepb", "Constituição do Estado da Paraíba (dispositivos sobre a DPE-PB)", "https://www.al.pb.leg.br/wp-content/uploads/2023/10/constituicao_estadual.pdf", "Fonte oficial ALPB, texto atualizado até a EC nº 53/2023; Defensoria nos arts. 140 a 146."), "marker": "Art. 286. A Universidade Estadual da Paraíba"},
        {**L("lc205-2024-pb", "Lei Complementar nº 205/2024 (Paraíba)", "https://sapl.al.pb.leg.br/media/sapl/public/materialegislativa/2024/125551/125551_texto_integral.pdf", "Fonte oficial ALPB/SAPL: autógrafo do PLC nº 33/2024, texto integral até o art. 143."), "marker": "Art. 143. Esta Lei Complementar entra em vigor"},
        {**L("lc58-2003-pb", "Lei Complementar nº 58/2003 (Paraíba)", "https://portal-antigo.tce.pb.gov.br/gestao/plano-de-cargos-1/ESTATUTODOSERVIDORatualizadoatLC190_2024.pdf", "Fonte oficial TCE-PB, atualizada até a LC nº 190/2024; texto integral até o art. 196."), "marker": "Art. 196 - Ficam revogadas"},
    ]},
    {"group": "Conhecimentos Gerais", "subject": "Conhecimentos Jurídicos e Institucionais", "topics": [
        {**L("cf88", "Constituição Federal de 1988 (arts. 5º, 37 e 134 – texto integral)", f"{P}/constituicao/constituicao.htm", "Base institucional do edital; o mesmo texto integral da Legislação da Defensoria."), "marker": "Art. 137. Os saldos financeiros"},
        {**L("lc80-1994", "Lei Complementar nº 80/1994 (Lei Orgânica Nacional da Defensoria Pública)", f"{P}/leis/lcp/lcp80.htm"), "marker": "Art. 149. Revogam"},
    ]},
    {"group": "Conhecimentos Específicos", "subject": "Administração Pública Aplicada às Defensorias", "topics": [
        {**L("lai", "Lei nº 12.527/2011 – Lei de Acesso à Informação", f"{P}/_ato2011-2014/2011/lei/l12527.htm"), "marker": "Art. 47"},
        {**L("lgpd", "Lei nº 13.709/2018 – LGPD", f"{P}/_ato2015-2018/2018/lei/l13709.htm"), "marker": "Art. 65"},
        {**L("l13460", "Lei nº 13.460/2017 – Direitos do usuário do serviço público", f"{P}/_ato2015-2018/2017/lei/l13460.htm"), "marker": "Art. 25"},
    ]},
    {"group": "Conhecimentos Específicos", "subject": "Direito do Consumidor", "topics": [
        {**L("cdc", "Lei nº 8.078/1990 – Código de Defesa do Consumidor", f"{P}/leis/l8078compilado.htm"), "marker": "Art. 119"},
    ]},
    {"group": "Conhecimentos Específicos", "subject": "Direito Constitucional", "topics": [
        {**L("cf88-b", "Constituição Federal de 1988 (inclui ADCT)", f"{P}/constituicao/constituicao.htm"), "marker": "Art. 137. Os saldos financeiros"},
    ]},
    {"group": "Conhecimentos Específicos", "subject": "Direito Administrativo", "topics": [
        {**L("l14133", "Lei nº 14.133/2021 – Licitações e Contratos", f"{P}/_ato2019-2022/2021/lei/l14133.htm"), "marker": "Art. 194"},
        {**L("l8429", "Lei nº 8.429/1992 – Improbidade Administrativa", f"{P}/leis/l8429.htm"), "marker": "Art. 25. Ficam revogadas"},
        {**L("l9784", "Lei nº 9.784/1999 – Processo Administrativo Federal (texto integral até o art. 70)", f"{P}/leis/l9784.htm", "Anulação e revogação no art. 53."), "marker": "Art. 70. Esta Lei entra em vigor"},
    ]},
    {"group": "Conhecimentos Específicos", "subject": "Direitos Humanos", "topics": [
        {**L("dudh", "Declaração Universal dos Direitos Humanos (ONU, 1948)", "https://www.pge.sp.gov.br/centrodeestudos/bibliotecavirtual/doc14/2decla.htm", "Fonte oficial: Procuradoria Geral do Estado de São Paulo; texto integral até o Artigo XXX."), "marker": "Artigo XXX"},

        {**L("d592", "Decreto nº 592/1992 – Pacto Internacional sobre Direitos Civis e Políticos (PIDCP)", f"{P}/decreto/1990-1994/d0592.htm"), "marker": "ARTIGO 53"},

        {**L("d678", "Decreto nº 678/1992 – Convenção Americana de Direitos Humanos (Pacto de São José)", f"{P}/decreto/d0678.htm"), "marker": "declaração interpretativa sobre os artigos 43 e 48"},
    ]},
    {"group": "Conhecimentos Específicos", "subject": "Direito da Criança e do Adolescente", "topics": [
        {**L("eca", "Lei nº 8.069/1990 – ECA (texto integral até o art. 267)", f"{P}/leis/l8069.htm"), "marker": "Art. 267. Revogam-se"},
        {**L("sinase", "Lei nº 12.594/2012 – SINASE", f"{P}/_ato2011-2014/2012/lei/l12594.htm"), "marker": "Art. 90"},
    ]},
    {"group": "Conhecimentos Específicos", "subject": "Direito do Idoso", "topics": [
        {**L("pni", "Lei nº 8.842/1994 – Política Nacional do Idoso", f"{P}/leis/l8842.htm"), "marker": "Art. 22. Revogam-se"},
        {**L("idoso", "Lei nº 10.741/2003 – Estatuto da Pessoa Idosa", f"{P}/leis/2003/l10.741.htm"), "marker": "Art. 118"},
    ]},
    {"group": "Conhecimentos Específicos", "subject": "Direito da Pessoa com Deficiência", "topics": [
        {**L("d6949", "Decreto nº 6.949/2009 – Convenção sobre os Direitos das Pessoas com Deficiência e Protocolo Facultativo", f"{P}/_ato2007-2010/2009/decreto/d6949.htm"), "marker": "Artigo 18 Os textos em árabe"},
        {**L("l7853", "Lei nº 7.853/1989 – Apoio às pessoas com deficiência", f"{P}/leis/l7853.htm"), "marker": "Art. 20. Revogam-se"},
        {**L("epd", "Lei nº 13.146/2015 – Estatuto da Pessoa com Deficiência (LBI)", f"{P}/_ato2015-2018/2015/lei/l13146.htm"), "marker": "Art. 127"},
    ]},
    {"group": "Conhecimentos Específicos", "subject": "Direito da Mulher", "topics": [
        {**L("mdp", "Lei nº 11.340/2006 – Lei Maria da Penha", f"{P}/_ato2004-2006/2006/lei/l11340.htm"), "marker": "Art. 46"},
        {**L("l12845", "Lei nº 12.845/2013 – Atendimento a vítimas de violência sexual", f"{P}/_ato2011-2014/2013/lei/l12845.htm"), "marker": "Art. 4"},
    ]},
    {"group": "Conhecimentos Específicos", "subject": "Direito da Pessoa em Situação de Rua", "topics": [
        {**L("d7053", "Decreto nº 7.053/2009 – Política Nacional para a População em Situação de Rua", f"{P}/_ato2007-2010/2009/decreto/d7053.htm"), "marker": "Art. 16"},
    ]},
]

def find_entry(key: str):
    for g in CATALOG:
        for t in g["topics"]:
            if t["key"] == key:
                return t
    return None

ALLOWED_HOSTS = ("planalto.gov.br", "presidencia.gov.br", "al.pb.gov.br", "al.pb.leg.br", "pb.gov.br", "defensoria.pb.def.br", "stf.jus.br", "enfam.jus.br", "senado.leg.br", "camara.leg.br", "normas.leg.br", "congressonacional.leg.br", "sp.gov.br")

# Fontes reserva oficiais quando a principal volta incompleta (o Planalto
# já cortou a CF no art. 24 vindo do servidor). STF publica a CF integral
# em PDF; é reserva, a principal continua sendo o texto compilado.
FONTES_RESERVA = {
    "cf88": ["https://www.stf.jus.br/arquivo/cms/legislacaoConstituicao/anexo/CF.pdf"],
    "cf88-b": ["https://www.stf.jus.br/arquivo/cms/legislacaoConstituicao/anexo/CF.pdf"],
    # ECA: a cópia guardada parava no art. 8º-A e o marcador antigo
    # ("Art. 267. Esta Lei entra em vigor") nunca existiu — vigência é o
    # art. 266 e o art. 267 revoga. Reserva oficial: texto compilado do
    # Planalto e, depois, o corpus da ENFAM (Judiciário).
    "eca": ["https://www.planalto.gov.br/ccivil_03/leis/l8069compilado.htm",
            "https://corpus927.enfam.jus.br/legislacao/eca-90"],
}


def _normalizar_marcador(texto: str) -> str:
    return re.sub(r"\s+([.,;:])", r"\1", re.sub(r"\s+", " ", texto or "")).strip().lower()


def marker_present(marker: str, texto: str) -> bool:
    """Marcador presente ignorando caixa e espaço antes da pontuação
    (a ENFAM grafa 'Art. 267 . Revogam-se').

    S-243: substring pura casava prefixo de artigo maior ("Art. 25"
    dentro de "Art. 250", "Art. 4" em "Art. 40", "Artigo XXX" em
    "XXXI") e cópia cortada passava como completa. O marcador precisa
    terminar em fronteira: depois dele não pode vir dígito nem letra
    (ponto, ordinal º e hífen de "Revogam-se" seguem valendo)."""
    if not marker:
        return True
    alvo = _normalizar_marcador(marker)
    # S-514: marcador terminando em digito nao casa artigo com
    # sufixo ("Art. 25" em "Art. 25-A", "Art. 4" no "4-A" com
    # ordinal): e outro artigo, e copia cortada passava como
    # completa. Terminando em letra, o hifen de "Revogam-se" vale.
    fronteira = r"(?![0-9a-zà-ÿ])"
    if alvo[-1:].isdigit():
        fronteira = (r"(?![0-9a-zà-ÿ]"
                     r"|[º°]?\s*-[a-z]{1,2}(?![0-9a-zà-ÿ]))")
    # S-539: marcador de artigo e cabecalho do artigo final, nao
    # mencao: copia cortada que so cita "conforme o Art. 119
    # desta Lei" no meio de outro artigo passava como completa.
    # So vale no inicio de linha (texto processado tem um
    # paragrafo logico por linha; marcador partido entre linhas
    # segue casando, espaco do alvo vira \s+). Marcador que nao
    # e artigo segue como trecho em qualquer posicao.
    corpo = re.sub(r"[ \t]+([.,;:])", r"\1",
                   re.sub(r"[ \t]+", " ", texto or "")).lower()
    padrao = re.escape(alvo).replace(r"\ ", r"\s+") + fronteira
    if alvo.startswith(("art.", "art ", "artigo ")):
        # S-574: linha de sumario ("Art. 119 .......... 45") e
        # cabecalho pelado no fim da copia cortada tambem comecam
        # a linha, mas nao sao o corpo do artigo final: o
        # marcador so vale com texto do artigo depois dele (na
        # mesma linha ou na seguinte, como na DUDH).
        for m in re.finditer(r"(?:^|\n)[^\S\n]*" + padrao,
                             corpo, re.M):
            fim_linha = corpo.find("\n", m.end())
            resto_linha = corpo[m.end():fim_linha if fim_linha >= 0
                                else len(corpo)]
            if re.fullmatch(r"\s*(?:\.\s*){2,}\d*\s*|\s*…\s*\d*\s*",
                            resto_linha):
                continue  # entrada de sumario, nao o artigo
            if re.search(r"[a-zà-ÿ]{2,}", corpo[m.end():]):
                return True
        return False
    return re.search(r"(?<![0-9a-zà-ÿ])" + padrao,
                     _normalizar_marcador(texto)) is not None

def host_ok(url: str) -> bool:
    """Allowlist estrita: https, host oficial (ou subdomínio dele), sem
    usuário/senha embutidos e sem porta estranha. A regex antiga aceitava
    o host como texto cru e recusava URL sem caminho."""
    from urllib.parse import urlparse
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
    return any(host == h or host.endswith("." + h) for h in ALLOWED_HOSTS)


class _RedirectSeguro(urllib.request.HTTPRedirectHandler):
    """Redirect só para host da allowlist: o urllib seguia 302 para
    qualquer endereço (SSRF para rede interna via site oficial aberto)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        from urllib.parse import urljoin
        destino = urljoin(req.full_url, newurl)
        if not host_ok(destino):
            raise ValueError("Redirecionamento para endereço não permitido.")
        return super().redirect_request(req, fp, code, msg, headers, destino)


def _abrir_url(req, timeout=20):
    return urllib.request.build_opener(_RedirectSeguro()).open(req, timeout=timeout)


def _descomprimir_gzip(dados: bytes, limite: int = 30 * 1024 * 1024) -> bytes:
    """Descomprime com teto de saída: gzip pequeno não vira GB na RAM."""
    dec = gzip.GzipFile(fileobj=__import__("io").BytesIO(dados))
    saida = dec.read(limite + 1)
    if len(saida) > limite:
        raise ValueError("Arquivo grande demais depois de descomprimir.")
    return saida

def _baixar_bytes(url: str) -> bytes:
    """Baixa com gzip e, se a conexão cortar no meio, retoma com Range
    em partes até completar o Content-Length. O Planalto já entregou a
    CF cortada no art. 24 para o servidor: read() simples não basta."""
    if not host_ok(url):
        raise ValueError("Endereço não permitido (use um site oficial https).")
    dados = bytearray()
    total = None
    codificado_gzip = None  # representação dos bytes já guardados
    ultimo_erro = None
    for tentativa in range(6):
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                                 "AppleWebKit/537.36 (KHTML, like Gecko) "
                                 "Chrome/126.0 Safari/537.36",
                   "Accept": "text/html,application/pdf,*/*",
                   # SEMPRE a mesma codificação: alternar gzip/identity
                   # entre tentativas fazia o Range retomar bytes de outra
                   # representação e a lei guardada saía cortada (ECA
                   # parava no art. 8º-A; busca 98/101/103/112 vazia).
                   "Accept-Encoding": "gzip"}
        if dados:
            # Range sobre a mesma representação (gzip continua gzip):
            # retoma os bytes comprimidos e só descomprime no fim.
            headers["Range"] = f"bytes={len(dados)}-"
        try:
            req = urllib.request.Request(url, headers=headers)
            with _abrir_url(req, timeout=20) as r:
                status = getattr(r, "status", 200)
                gzip_resp = (r.headers.get("Content-Encoding") or "").lower() == "gzip"
                if dados and codificado_gzip is not None and gzip_resp != codificado_gzip:
                    # servidor trocou a representação no meio da retomada:
                    # os bytes guardados não servem para este Range.
                    dados = bytearray(); total = None; codificado_gzip = None
                    if status != 200:
                        raise ValueError("representação trocou na retomada; recomeçando")
                if dados and status == 200:
                    dados = bytearray(); total = None  # ignorou o Range: recomeça
                codificado_gzip = gzip_resp
                crange = r.headers.get("Content-Range") or ""
                # S-388: conferir o inicio do Content-Range. 206
                # desalinhado anexava os bytes aos ja guardados e a
                # lei saia duplicada/corrompida; comecando do zero o
                # corpo serve como recomeco, outro inicio descarta
                # tudo e a proxima tentativa baixa sem Range.
                m = re.match(r"\s*bytes\s+(\d+)-(\d+)/(\d+|\*)\s*$",
                             crange)
                if status == 206:
                    if not m:
                        dados = bytearray(); total = None
                        codificado_gzip = None
                        raise ValueError(
                            "Content-Range invalido; recomeçando")
                    inicio = int(m.group(1))
                    if inicio != len(dados):
                        if inicio == 0:
                            dados = bytearray()
                        else:
                            dados = bytearray(); total = None
                            codificado_gzip = None
                            raise ValueError(
                                "Range desalinhado; recomeçando")
                    if m.group(3) != "*":
                        total = int(m.group(3))
                elif m and m.group(3) != "*":
                    total = int(m.group(3))
                elif r.headers.get("Content-Length") and not dados:
                    try:
                        total = int(r.headers["Content-Length"])
                    except ValueError:
                        total = None  # header invalido: sem total
                while True:
                    bloco = r.read(256 * 1024)
                    if not bloco:
                        break
                    dados.extend(bloco)
                    if len(dados) > 30 * 1024 * 1024:
                        raise ValueError("Arquivo grande demais.")
            if total is None or len(dados) >= total:
                # S-388: corpo alem do total declarado nao entra
                bruto = bytes(dados[:total]) if total else bytes(dados)
                return _descomprimir_gzip(bruto) if codificado_gzip else bruto
            ultimo_erro = ValueError(f"incompleto: {len(dados)} de {total} bytes")
        except urllib.error.HTTPError as exc:
            # S-388: 416 com os bytes ja completos (Content-Range
            # bytes */total) aceita o que tem; repetir o mesmo
            # Range fora do limite nunca ia completar. Sem total
            # conferivel, descarta e recomeça sem Range.
            if exc.code == 416 and dados:
                m = re.search(r"/(\d+)\s*$",
                              (exc.headers or {}).get(
                                  "Content-Range") or "")
                if m and len(dados) >= int(m.group(1)):
                    bruto = bytes(dados[:int(m.group(1))])
                    return (_descomprimir_gzip(bruto)
                            if codificado_gzip else bruto)
                dados = bytearray(); total = None
                codificado_gzip = None
            ultimo_erro = exc
            time.sleep(min(0.5 * (tentativa + 1), 2.0))
        except Exception as exc:  # corta no meio: retoma de onde parou
            ultimo_erro = exc
            if isinstance(exc, ValueError) and ("grande demais" in str(exc)
                                                or "não permitido" in str(exc)):
                raise  # SSRF/tamanho: repetir não muda a resposta
            time.sleep(min(0.5 * (tentativa + 1), 2.0))
    raise ValueError(f"Não consegui baixar o texto completo: {ultimo_erro}")

def texto_quebrado(content: str) -> bool:
    """Cópia com caractere de substituição (�) em qualquer posição:
    tratada como vencida para baixar de novo da fonte oficial
    (M-013; antes só os 5000 primeiros caracteres eram olhados)."""
    return bool(content) and "�" in content


def _decodificar(raw: bytes) -> str:
    """Bytes da fonte oficial -> texto sem fabricar � (S-074).

    Byte indefinido no cp1252 (0x81, 0x8d, 0x8f, 0x90, 0x9d) com
    errors="replace" virava � no meio da lei. Esses bytes não têm
    glifo no cp1252; caem para o caractere latin-1 correspondente
    (controle C1, removido na exibição) em vez do � visível.
    """
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff") or raw[:2000].count(b"\x00") > 100:
        return raw.decode("utf-16", errors="replace")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        pass
    try:
        return raw.decode("cp1252")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="cp1252_indefinido")


def _cp1252_indefinido(exc: UnicodeDecodeError):
    return (exc.object[exc.start:exc.end].decode("latin-1"), exc.end)


codecs.register_error("cp1252_indefinido", _cp1252_indefinido)


def download(url: str) -> str:
    return _decodificar(_baixar_bytes(url))

# Cabeçalho corrido do PDF da CF do STF: cada página traz "sumário" e
# "Art. 5º, VIII" no topo. Sem remover, cada cabeçalho virava um artigo
# falso e deslocava todos os rótulos (filtro do art. 37 terminava no § 10
# e os §§ 11-16 apareciam como "Art. 38, II").
_CABECALHO_PDF_RE = re.compile(
    r"^(sum[áa]rio|Art\.\s*\d+\s*[º°o]?\s*,\s*([IVXLC]+|§.*|caput.*))$", re.I)

_NOVO_PARAGRAFO_RE = re.compile(
    r"^(Art\.?\s*\d|§|Par[áa]grafo [úu]nico|[IVXLC]+\s*[-–—.]|[a-z]\)|"
    r"\d+\s*[-–.)]|\(|T[ÍI]TULO\s|CAP[ÍI]TULO\s|SE[ÇC][ÃA]O\s|"
    r"SUBSE[ÇC][ÃA]O\s|LIVRO\s|PARTE\s|ATO DAS DISPOSI|PRE[ÂA]MBULO)", re.I)


# Palavras que a extracao do PDF oficial (CF/STF) parte com espaco no
# meio ("jurisdicio nal", "Consti tuicao", "admi nistrativa" no
# art. 134, auditoria 22/12). Junta so pares conhecidos/curados --
# nunca heuristica generica, para nao colar palavra legitima.
_PALAVRAS_QUEBRADAS = [
    (r"jurisdicio nal", "jurisdicional"),
    (r"Consti tui\u00e7\u00e3o", "Constitui\u00e7\u00e3o"),
    (r"consti tui\u00e7\u00e3o", "constitui\u00e7\u00e3o"),
    (r"admi nistrativ", "administrativ"),
    (r"funcio nal", "funcional"),
    (r"or\u00e7ament\u00e1 ria", "or\u00e7ament\u00e1ria"),
    (r"Defen soria", "Defensoria"),
    (r"defen soria", "defensoria"),
]

def juntar_palavras_quebradas(texto: str) -> str:
    """Corrige palavra partida com espaco na extracao da fonte oficial."""
    out = texto or ""
    for padrao, junta in _PALAVRAS_QUEBRADAS:
        out = re.sub(padrao, junta, out)
    return out

def reflow_text(raw: str) -> str:
    """Junta linhas quebradas no meio da frase em parágrafos lógicos.

    O texto oficial vem quebrado em fragmentos de ~70 caracteres (HTML do
    Planalto e PDF do STF). Sem juntar, um fragmento começando com
    "parte."/ "título," era lido como título e encerrava o artigo no meio,
    e inciso/parágrafo saíam deslocados. Uma linha por parágrafo lógico:
    caput, cada inciso, cada §, cada alínea, título, anotação."""
    out, cur = [], ""
    for linha in (raw or "").replace("\xad", "").split("\n"):
        l = re.sub(r"\s+", " ", linha.replace("\xa0", " ")).strip()
        if not l:
            if cur:
                out.append(cur); cur = ""
            continue
        if cur == "Art." and l[:1].isdigit():
            cur += " " + l
        elif not cur or _NOVO_PARAGRAFO_RE.match(l) or cur.startswith("("):
            if cur:
                out.append(cur)
            cur = l
        elif cur.endswith("-") and l[:1].islower():
            cur = cur[:-1] + l  # palavra hifenizada na quebra de linha
        else:
            cur += " " + l
    if cur:
        out.append(cur)
    return juntar_palavras_quebradas("\n".join(out))


def texto_fragmentado(content: str) -> bool:
    """Cópia guardada no formato antigo (fragmentos de linha, cabeçalhos
    de página do PDF): tratada como vencida para baixar e curar sozinha."""
    if not content:
        return False
    if "\nsumário\n" in content or "\nSUMÁRIO\n" in content:
        return True
    linhas = [l for l in content.split("\n") if l.strip()]
    if len(linhas) < 800:
        return False
    curtas = sum(1 for l in linhas if len(l) < 75)
    return curtas / len(linhas) > 0.72


def _pdf_to_text(raw: bytes) -> str:
    import fitz  # PyMuPDF, já é dependência do backend
    doc = fitz.open(stream=raw, filetype="pdf")
    linhas = []
    for pagina in doc:
        for linha in pagina.get_text().split("\n"):
            txt = re.sub(r"\s+", " ", linha.replace("\xa0", " ").replace("\xad", "")).strip()
            if not txt or re.fullmatch(r"\d{1,4}", txt):
                continue  # rodapé com número de página solto
            if _CABECALHO_PDF_RE.match(txt):
                continue  # cabeçalho corrido ("sumário", "Art. 5º, VIII")
            linhas.append(txt)
    # fora a capa/sumário inicial: o corpo começa no PREÂMBULO (CF) ou
    # no primeiro artigo, o que vier primeiro depois do sumário
    inicio = 0
    for i, l in enumerate(linhas):
        if re.match(r"^PRE[ÂA]MBULO\b", l, re.I):
            inicio = i
            break
    return limpar_historico_texto(reflow_text("\n".join(linhas[inicio:])))

def _classes_css_ocultas_tachadas(soup):
    """S-563: classes que a folha <style> da pagina oculta ou
    tacha. So seletor simples de classe (.oculto, span.revogado)
    em regra de topo: regra dentro de @media nao apaga texto da
    tela e classe sem regra na pagina nao esconde nada.
    S-598: seletor de id simples (#oculto, p#revogado) idem --
    so a classe era lida e o trecho oculto/tachado por id
    vazava. S-610: opacity:0 (classe/id) tambem e trecho
    invisivel na pagina, igual a display/visibility.
    S-622: visibility:collapse idem -- fora de linha/coluna
    de tabela o navegador trata como hidden.
    S-647: font-size:0 e color:transparent (classe/id) tambem
    sao trecho invisivel na pagina, igual a opacity:0.
    S-708: escala zero (classe/id) idem -- tamanho zero.
    S-720: filter:opacity(0) (classe/id) idem -- transparente.
    S-732: clip-path de recorte total (classe/id) idem.
    S-870: rotate:x/y de perfil (classe/id) idem -- plano
    perpendicular a tela, igual ao transform do S-858.
    Devolve ((classes, ids), ...) por efeito."""
    sem_display, invisiveis, tachadas = set(), set(), set()
    ids_sem_display, ids_invisiveis, ids_tachados = set(), set(), set()
    transparentes, ids_transparentes = set(), set()
    fonte_zero, ids_fonte_zero = set(), set()
    cor_transparente, ids_cor_transparente = set(), set()
    escala_zero, ids_escala_zero = set(), set()
    # S-870: giro de perfil pela propriedade rotate (classe/id)
    giro_perfil, ids_giro_perfil = set(), set()
    filtro_zero, ids_filtro_zero = set(), set()
    clip_total, ids_clip_total = set(), set()
    clip_rect, ids_clip_rect = set(), set()
    # S-822: dimensao zero + overflow hidden (classe/id), por eixo
    dimensao_v, ids_dimensao_v = set(), set()
    dimensao_h, ids_dimensao_h = set(), set()
    # S-834: deslocado para fora da tela (classe/id), por mecanismo
    fora_tela = {m: (set(), set()) for m in _MECANISMOS_FORA}
    for tag in soup.find_all("style"):
        if any(p.name in ("template", "svg", "noscript", "iframe")
               for p in tag.parents):
            continue
        css = re.sub(r"/\*.*?\*/", "", tag.get_text(), flags=re.S)
        i = 0
        while i < len(css):
            abre = css.find("{", i)
            if abre < 0:
                break
            seletores = css[i:abre].rsplit(";", 1)[-1].strip()
            profundidade, j = 0, abre
            while j < len(css):
                if css[j] == "{":
                    profundidade += 1
                elif css[j] == "}":
                    profundidade -= 1
                    if profundidade == 0:
                        break
                j += 1
            corpo = css[abre + 1:j]
            i = j + 1
            if not seletores or seletores.startswith("@") \
                    or "{" in corpo:
                continue
            declaracoes = re.sub(r"\s+", "", corpo.lower())
            for seletor in seletores.split(","):
                m = re.fullmatch(r"(?:[a-zA-Z][\w-]*)?\.([A-Za-z_][\w-]*)",
                                 seletor.strip())
                mid = re.fullmatch(r"(?:[a-zA-Z][\w-]*)?#([A-Za-z_][\w-]*)",
                                   seletor.strip())
                if not m and not mid:
                    continue
                if "display:none" in declaracoes:
                    (sem_display if m else ids_sem_display).add(
                        (m or mid).group(1))
                if "visibility:hidden" in declaracoes \
                        or "visibility:collapse" in declaracoes:
                    (invisiveis if m else ids_invisiveis).add(
                        (m or mid).group(1))
                if "line-through" in declaracoes:
                    (tachadas if m else ids_tachados).add(
                        (m or mid).group(1))
                if _OPACIDADE_ZERO_RE.search(declaracoes):
                    (transparentes if m else ids_transparentes).add(
                        (m or mid).group(1))
                if _FONTE_ZERO_RE.search(declaracoes):
                    (fonte_zero if m else ids_fonte_zero).add(
                        (m or mid).group(1))
                if _COR_TRANSPARENTE_RE.search(declaracoes):
                    (cor_transparente if m
                     else ids_cor_transparente).add(
                        (m or mid).group(1))
                if _ESCALA_ZERO_RE.search(declaracoes):
                    (escala_zero if m
                     else ids_escala_zero).add(
                        (m or mid).group(1))
                if _GIRO_PERFIL_RE.search(declaracoes):
                    (giro_perfil if m
                     else ids_giro_perfil).add(
                        (m or mid).group(1))
                if _FILTRO_OPACIDADE_ZERO_RE.search(declaracoes):
                    (filtro_zero if m
                     else ids_filtro_zero).add(
                        (m or mid).group(1))
                if _clip_path_total(declaracoes, corpo.lower()):
                    (clip_total if m
                     else ids_clip_total).add(
                        (m or mid).group(1))
                if _clip_rect_zero(declaracoes):
                    (clip_rect if m
                     else ids_clip_rect).add(
                        (m or mid).group(1))
                for eixo in _dimensao_zero_oculta(declaracoes):
                    if eixo == "v":
                        (dimensao_v if m
                         else ids_dimensao_v).add((m or mid).group(1))
                    else:
                        (dimensao_h if m
                         else ids_dimensao_h).add((m or mid).group(1))
                for mecanismo in _fora_da_tela(declaracoes):
                    fora_tela[mecanismo][0 if m else 1].add(
                        (m or mid).group(1))
    return ((sem_display, ids_sem_display),
            (invisiveis, ids_invisiveis),
            (tachadas, ids_tachados),
            (transparentes, ids_transparentes),
            (fonte_zero, ids_fonte_zero),
            (cor_transparente, ids_cor_transparente),
            (escala_zero, ids_escala_zero),
            (giro_perfil, ids_giro_perfil),
            (filtro_zero, ids_filtro_zero),
            (clip_total, ids_clip_total),
            (clip_rect, ids_clip_rect),
            ((dimensao_v, ids_dimensao_v),
             (dimensao_h, ids_dimensao_h)),
            tuple(fora_tela[m] for m in _MECANISMOS_FORA))


# S-610: opacity:0/0.0/.0/0% (com ou sem !important) sobre
# declaracao sem espacos; opacity:0.5 e parcial e fica.
_OPACIDADE_ZERO_RE = re.compile(
    r"opacity:(?:0+(?:\.0*)?|\.0+)%?(?:!important)?(?:;|$)")

# S-647: font-size:0/0px/0.0em (com ou sem !important) sobre
# declaracao sem espacos; font-size:0.5em e parcial e fica.
_FONTE_ZERO_RE = re.compile(
    r"font-size:(?:0+(?:\.0*)?|\.0+)"
    r"(?:px|em|rem|pt|pc|in|cm|mm|%|vw|vh|vmin|vmax|ex|ch)?"
    r"(?:!important)?(?:;|$)")

# S-647: color:transparent ou rgba com alfa zero sobre
# declaracao sem espacos; background-color nao casa (o
# lookbehind exige inicio ou separador antes de "color").
# S-683: o mesmo alfa zero nas outras grafias -- rgb()/hsl()
# com virgula ou barra ("rgb(0,0,0,0)", "rgb(0 0 0 / 0)" sem
# espacos vira "rgb(000/0)") e hex com alfa ("#0000",
# "#ff000000"); alfa parcial segue visivel.
# S-696: -webkit-text-fill-color transparente/alfa zero idem --
# o preenchimento do texto vence o color no navegador e o
# lookbehind impedia o "color" de text-fill-color de casar.
_COR_TRANSPARENTE_RE = re.compile(
    r"(?<![-\w])(?:color|-webkit-text-fill-color|"
    r"text-fill-color):(?:transparent"
    r"|rgba?\(\d+,\d+,\d+,0+(?:\.0*)?%?\)"
    r"|hsla?\(\d+(?:\.\d+)?(?:deg|rad|grad|turn)?,\d+(?:\.\d+)?%,"
    r"\d+(?:\.\d+)?%,0+(?:\.0*)?%?\)"
    r"|(?:rgb|hsl)a?\([^)]*/(?:0+(?:\.0*)?|\.0+)%?\)"
    r"|#(?:[0-9a-f]{3}0|[0-9a-f]{6}00))"
    r"(?:!important)?(?:;|$)")

# S-708: escala zero sobre declaracao sem espacos --
# transform:scale(0)/scaleX(0)/scaleY(0.0) e a propriedade
# scale:0 renderizam com tamanho zero; escala parcial
# (scale(0.5)) segue visivel e fica.
# S-748: segundo argumento zerado idem -- scale(1,0) e
# scale3d(1,0,1) achatam a altura a zero; so o primeiro
# argumento era lido. scale3d(1,1,0) (so o z) segue visivel:
# o salto pula um argumento so, nunca dois.
# S-786: matrix() com eixo zerado idem -- matrix(0,0,0,0,..),
# matrix(1,0,0,0,..) e matrix(0,0,0,1,..) achatam a area a
# zero igual ao scale(0); so a forma scale era lida.
# Identidade e rotacao (matrix(0,1,-1,0,..)) seguem visiveis.
# S-858: virado de perfil idem -- rotateX/rotateY de 90deg
# (ou -90/270) poe o plano perpendicular a tela e a
# projecao tem altura/largura zero, igual a escala zero;
# inclinacao parcial (45deg) e giro no plano (rotate(90deg),
# texto de lado) seguem visiveis.
_ESCALA_ZERO_RE = re.compile(
    r"(?:transform:[^;]*?rotate[xy]\("
    r"(?:-?90(?:\.0*)?|270(?:\.0*)?)deg\)"
    r"|transform:[^;]*?scale(?:x|y|3d)?\((?:[^,()]+,)?"
    r"(?:0+(?:\.0*)?|\.0+)%?(?:,|\)|$)"
    r"|transform:[^;]*?matrix\((?:"
    r"(?:0+(?:\.0*)?|\.0+),(?:0+(?:\.0*)?|\.0+),"
    r"(?:0+(?:\.0*)?|\.0+),(?:0+(?:\.0*)?|\.0+)"
    r"|[^,()]+,(?:0+(?:\.0*)?|\.0+),(?:0+(?:\.0*)?|\.0+),"
    r"(?:0+(?:\.0*)?|\.0+)"
    r"|(?:0+(?:\.0*)?|\.0+),(?:0+(?:\.0*)?|\.0+),"
    r"(?:0+(?:\.0*)?|\.0+),[^,()]+),"
    r"|(?<![-\w])scale:(?:0+(?:\.0*)?|\.0+)%?"
    r"(?:!important)?(?:;|$))")

# S-870: propriedade individual de giro de perfil sobre
# declaracao sem espacos -- "rotate:x90deg"/"rotate:y-90deg"
# (ou 270deg/0.25turn/100grad) poe o plano perpendicular a
# tela igual ao transform:rotateX(90deg) do S-858; so a
# forma dentro do transform era lida. Giro no plano
# ("rotate:90deg", "rotate:z90deg") e inclinacao parcial
# ("rotate:x45deg") seguem visiveis. Mecanismo proprio: a
# propriedade compoe com o transform, uma nao reexibe a
# outra (padrao do translate do S-846).
_GIRO_PERFIL_RE = re.compile(
    r"(?<![-\w])rotate:[xy](?:"
    r"(?:-?90(?:\.0*)?|270(?:\.0*)?)deg"
    r"|(?:-?0?\.25|0\.75)turn"
    r"|(?:-?100(?:\.0*)?|300(?:\.0*)?)grad)"
    r"(?:!important)?(?:;|$)")

# S-720: filter:opacity(0) sobre declaracao sem espacos --
# o filtro renderiza o trecho transparente igual a
# opacity:0; parcial (opacity(0.5)) fica e backdrop-filter
# nao casa (so o fundo some, o texto segue visivel).
_FILTRO_OPACIDADE_ZERO_RE = re.compile(
    r"(?<![-\w])(?:-webkit-)?filter:[^;]*?opacity\("
    r"(?:0+(?:\.0*)?|\.0+)%?\)")

# S-732: clip-path de recorte total sobre declaracao sem
# espacos -- inset(>=50%) recorta dos quatro lados ate nao
# sobrar nada e circle(0) tem raio zero; parcial fica.
# S-759: polygon so com coordenadas zero (area zero, espacos
# removidos colam os zeros) e ellipse com raio zero idem --
# recorte degenerado nao deixa nada visivel; triangulo e
# ellipse com raios seguem visiveis.
# S-798: rect()/xywh() zerados do clip-path idem --
# rect(0,0,0,0)/xywh(0 0 0 0) recortam a area zero igual ao
# clip:rect classico do S-771; recorte parcial segue visivel.
_CLIP_TOTAL_RE = re.compile(
    r"(?<![-\w])(?:-webkit-)?clip-path:"
    r"(?:inset\((?:[5-9]\d|\d{3,})(?:\.\d+)?%\)"
    r"|circle\((?:0+(?:\.0*)?|\.0+)%?(?:at[^)]*)?\)"
    r"|polygon\((?:nonzero,|evenodd,)?[0.,]+\)"
    r"|ellipse\((?:0+(?:\.0*)?|\.0+)(?:%|px|em|rem|pt|vw|vh)?"
    r"(?:[0-9.]+(?:%|px|em|rem|pt|vw|vh)?)?(?:at[^)]*)?\)"
    r"|(?:rect|xywh)\((?:0+(?:\.0*)?"
    r"(?:px|em|rem|pt|%)?,?){4}\))")


# S-771: clip:rect(0,0,0,0) (forma classica, anterior ao
# clip-path) com position:absolute/fixed na mesma declaracao
# renderiza invisivel igual ao clip-path total do S-732; sem
# posicionamento o navegador ignora o clip e o trecho fica.
# Recorte parcial (rect(0,100px,100px,0)) segue visivel.
_CLIP_RECT_ZERO_RE = re.compile(
    r"(?<![-\w])clip:rect\((?:0+(?:\.0*)?"
    r"(?:px|em|rem|pt|%)?,?){4}\)")


def _clip_rect_zero(declaracoes: str) -> bool:
    return bool(
        _CLIP_RECT_ZERO_RE.search(declaracoes)
        and re.search(r"(?<![-\w])position:(?:absolute|fixed)"
                      r"(?:;|$)", declaracoes))


# S-822: dimensao zerada com overflow escondido na mesma
# declaracao ("height:0;overflow:hidden", forma classica de
# trecho recolhido) renderiza invisivel igual ao clip total;
# so display/visibility/opacity/clip eram lidos. Sem overflow
# o conteudo vaza e aparece, entao nao conta. Devolve os
# eixos ocultos ("v" altura, "h" largura): overflow-x so
# esconde a largura, overflow-y so a altura.
_DIM_ZERO_RE = (r"(?:0+(?:\.0*)?|\.0+)"
                r"(?:px|em|rem|pt|pc|in|cm|mm|%|vw|vh|vmin|vmax|"
                r"ex|ch)?(?:!important)?(?:;|$)")


def _dimensao_zero_oculta(declaracoes: str) -> set:
    eixos = set()
    for eixo, prop, transbordo in (
            ("v", r"(?:max-)?height", r"overflow(?:-y)?"),
            ("h", r"(?:max-)?width", r"overflow(?:-x)?")):
        if re.search(r"(?<![-\w])" + prop + r":" + _DIM_ZERO_RE,
                     declaracoes) and re.search(
                r"(?<![-\w])" + transbordo
                + r":hidden(?:!important)?(?:;|$)", declaracoes):
            eixos.add(eixo)
    return eixos


def _reexibe_dimensao(estilo: str, eixo: str) -> bool:
    """Inline que reexibe o eixo oculto por classe/id: dimensao
    nao-zero do mesmo eixo ou overflow nao-escondido dele."""
    prop = r"(?:max-)?height" if eixo == "v" else r"(?:max-)?width"
    transbordo = r"overflow(?:-y)?" if eixo == "v" \
        else r"overflow(?:-x)?"
    if re.search(r"(?<![-\w])" + prop + r":", estilo) and not \
            re.search(r"(?<![-\w])" + prop + r":" + _DIM_ZERO_RE,
                      estilo):
        return True
    return bool(
        re.search(r"(?<![-\w])" + transbordo + r":", estilo)
        and not re.search(
            r"(?<![-\w])" + transbordo
            + r":hidden(?:!important)?(?:;|$)", estilo))


# S-834: trecho deslocado para fora da tela na mesma
# declaracao ("text-indent:-9999px", "position:absolute;
# left:-9999px", "transform:translateX(-9999px)", formas
# classicas de texto so para leitor de tela) renderiza
# invisivel igual ao clip total; so display/visibility/
# opacity/clip/dimensao eram lidos. Deslocamento pequeno
# segue visivel e left/top sem posicionamento o navegador
# ignora. Devolve os mecanismos ("indent", "pos-h",
# "pos-v", "trans") p/ o inline reexibir o mesmo.
_MECANISMOS_FORA = ("indent", "pos-h", "pos-v", "trans",
                    "trans-prop")
_DESLOCAMENTO_RE = (r"-?\d{3,}(?:\.\d+)?"
                    r"(?:px|em|rem|pt|pc|in|cm|mm|%|vw|vh|"
                    r"vmin|vmax|ex|ch)")


def _fora_da_tela(declaracoes: str) -> set:
    mecanismos = set()
    if re.search(r"(?<![-\w])text-indent:" + _DESLOCAMENTO_RE
                 + r"(?:!important)?(?:;|$)", declaracoes):
        mecanismos.add("indent")
    if re.search(r"(?<![-\w])position:(?:absolute|fixed)"
                 r"(?:!important)?(?:;|$)", declaracoes):
        if re.search(r"(?<![-\w])(?:left|right):"
                     + _DESLOCAMENTO_RE
                     + r"(?:!important)?(?:;|$)", declaracoes):
            mecanismos.add("pos-h")
        if re.search(r"(?<![-\w])(?:top|bottom):"
                     + _DESLOCAMENTO_RE
                     + r"(?:!important)?(?:;|$)", declaracoes):
            mecanismos.add("pos-v")
    if re.search(r"(?<![-\w])transform:[^;]*?translate"
                 r"(?:x|y|3d)?\((?:[^,()]+,)?"
                 + _DESLOCAMENTO_RE, declaracoes):
        mecanismos.add("trans")
    # S-846: propriedade individual ("translate:-9999px",
    # "translate:0 -9999px") desloca igual a forma dentro
    # do transform; so aquela era lida. Mecanismo proprio:
    # as duas propriedades compoem, uma nao reexibe a outra.
    if re.search(r"(?<![-\w])translate:[^;]*?"
                 + _DESLOCAMENTO_RE, declaracoes):
        mecanismos.add("trans-prop")
    return mecanismos


def _reexibe_fora(estilo: str, mecanismo: str) -> bool:
    """Inline que reexibe o mecanismo oculto por classe/id:
    mesma propriedade com valor normal (ou position que nao
    e absolute/fixed, p/ o deslocamento posicional)."""
    if mecanismo == "indent":
        return bool(
            re.search(r"(?<![-\w])text-indent:", estilo)
            and not re.search(
                r"(?<![-\w])text-indent:" + _DESLOCAMENTO_RE,
                estilo))
    if mecanismo in ("pos-h", "pos-v"):
        if re.search(r"(?<![-\w])position:", estilo) and not \
                re.search(r"(?<![-\w])position:(?:absolute|fixed)"
                          r"(?:!important)?(?:;|$)", estilo):
            return True
        prop = r"(?:left|right)" if mecanismo == "pos-h" \
            else r"(?:top|bottom)"
        return bool(
            re.search(r"(?<![-\w])" + prop + r":", estilo)
            and not re.search(
                r"(?<![-\w])" + prop + r":" + _DESLOCAMENTO_RE,
                estilo))
    if mecanismo == "trans-prop":
        return bool(
            re.search(r"(?<![-\w])translate:", estilo)
            and "trans-prop" not in _fora_da_tela(estilo))
    return bool(
        re.search(r"(?<![-\w])transform:", estilo)
        and "trans" not in _fora_da_tela(estilo))


def _clip_path_total(declaracoes: str, bruto: str = "") -> bool:
    """S-810: inset com varios argumentos que somam o recorte
    total ("inset(50% 0)", "inset(40% 0 60%)", "inset(0 10% 0
    90%)") e ellipse com o segundo raio zerado ("ellipse(50%
    0)") tambem nao deixam nada visivel; so o inset de um
    argumento e o primeiro raio da ellipse eram lidos
    (_CLIP_TOTAL_RE). Os argumentos sao lidos do texto com
    espacos (bruto): sem espacos "inset(10% 0 60%)" cola em
    "10%060%" e parece outro recorte. Recorte parcial segue
    visivel."""
    if _CLIP_TOTAL_RE.search(declaracoes):
        return True
    for m in re.finditer(
            r"(?<![-\w])(?:-webkit-)?clip-path\s*:\s*"
            r"(inset|ellipse)\(([^)]*)\)", bruto or declaracoes):
        valores = []
        for token in m.group(2).replace(",", " ").split():
            if token in ("round", "at"):
                break
            mt = re.fullmatch(
                r"(\d+(?:\.\d+)?|\.\d+)"
                r"(%|px|em|rem|pt|pc|in|cm|mm|vw|vh|vmin|vmax|ex|ch)?",
                token)
            if not mt:  # calc()/var(): nao da para decidir
                valores = []
                break
            valores.append((float(mt.group(1)), mt.group(2) or ""))
        if m.group(1) == "ellipse":
            if len(valores) >= 2 and (valores[0][0] == 0
                                      or valores[1][0] == 0):
                return True
            continue
        # inset: 2 valores = vertical/horizontal (cada um vale
        # dos dois lados); 3 = topo/horizontal/base; 4 = topo/
        # direita/base/esquerda. So % decide sem saber o tamanho.
        def _pct(i):
            return valores[i][0] if valores[i][1] == "%" else None
        if len(valores) == 2:
            if (_pct(0) or 0) >= 50 or (_pct(1) or 0) >= 50:
                return True
        elif len(valores) == 3:
            if _pct(0) is not None and _pct(2) is not None \
                    and _pct(0) + _pct(2) >= 100:
                return True
        elif len(valores) >= 4:
            if ((_pct(0) is not None and _pct(2) is not None
                 and _pct(0) + _pct(2) >= 100)
                    or (_pct(1) is not None and _pct(3) is not None
                        and _pct(1) + _pct(3) >= 100)):
                return True
    return False


def _estilo_inline(tag) -> str:
    """Style inline sem espacos nem comentario CSS (S-587:
    "display:/**/none" oculta no navegador e nao casava a
    comparacao; a folha <style> ja tinha o comentario fora)."""
    sem_comentario = re.sub(r"/\*.*?\*/", "",
                            (tag.get("style") or "").lower(),
                            flags=re.S)
    return re.sub(r"\s+", "", sem_comentario)


def _remover_revogados(soup, classes_tachadas=frozenset()) -> None:
    """Remove redações históricas/revogadas do texto compilado do Planalto.

    O Planalto mantém TODAS as redações anteriores no HTML: as revogadas
    vêm tachadas, ora com <strike>/<s>/<del>, ora só com CSS inline
    (style="text-decoration:line-through" num <span>). Remover só as tags
    deixava as versões via CSS no texto — a LGPD mostrava o art. 5º, VIII
    quatro vezes (original, MP 869/2018, MP 1.317/2025 e a vigente).
    Só a redação vigente (sem tachado) fica."""
    classes_tachadas, ids_tachados = (
        classes_tachadas if isinstance(classes_tachadas, tuple)
        else (classes_tachadas, frozenset()))
    for tag in soup.find_all(["strike", "s", "del"]):
        tag.decompose()
    for tag in list(soup.find_all(True)):
        if tag.attrs is None or tag.parent is None:
            continue  # já removido junto com um ancestral tachado
        estilo = _estilo_inline(tag)
        # S-563: tachado por classe da folha <style> tambem e
        # redacao revogada; inline sem tachado reexibe e vence.
        tachado_classe = bool(
            set(tag.get("class") or []) & classes_tachadas
            or tag.get("id") in ids_tachados) \
            and "text-decoration:none" not in estilo
        if "line-through" in estilo or tachado_classe:
            tag.decompose()


_ROTULO_TRECHO_RE = re.compile(
    r"^(Art\.?\s*\d+[º°o]?(?:-[A-Z])?|[IVXLC]+(?:-[A-Z])?|§\s*\d+[º°o]?(?:-[A-Z])?|Par[áa]grafo [úu]nico)(?=[\s\-–—.])", re.I)


def limpar_historico_texto(text: str) -> str:
    """Última passada: mesmo artigo/inciso/§ em linhas seguidas é redação
    histórica que escapou do tachado (ex.: CF art. 170, IX vazio + vigente;
    ADCT art. 83 incluído + redação nova). No Planalto a vigente é a ÚLTIMA,
    então a anterior cai. Parágrafo único/alínea ficam fora: repetem de
    forma legítima em artigos vizinhos."""
    import difflib
    linhas = [l for l in (text or "").split("\n")]
    out = []
    for i, linha in enumerate(linhas):
        atual = linha.strip()
        proxima = linhas[i + 1].strip() if i + 1 < len(linhas) else ""
        ma, mb = _ROTULO_TRECHO_RE.match(atual), _ROTULO_TRECHO_RE.match(proxima)
        if (ma and mb and ma.group(1).lower() == mb.group(1).lower()
                and not atual.lower().startswith("par")):
            historica = (
                len(atual) <= len(ma.group(1)) + 3  # resíduo vazio do tachado
                or "(reda" in atual.lower() or "(reda" in proxima.lower()
                or "(inclu" in atual.lower()
                or difflib.SequenceMatcher(None, atual, proxima).ratio() > 0.5)
            if historica:
                continue
        if out and atual and out[-1].strip() == atual:
            continue  # linha idêntica repetida em seguida
        out.append(linha)
    return "\n".join(out)


def texto_com_historico(content: str) -> bool:
    """Cópia guardada com redações históricas repetidas (antes da correção
    do tachado via CSS): mesmo rótulo (artigo/inciso/§) em linhas seguidas,
    com anotação de redação nova numa delas. Tratada como vencida para
    baixar de novo já só com a redação vigente."""
    linhas = [l.strip() for l in (content or "").split("\n") if l.strip()]
    for a, b in zip(linhas, linhas[1:]):
        ma, mb = _ROTULO_TRECHO_RE.match(a), _ROTULO_TRECHO_RE.match(b)
        if ma and mb and ma.group(1).lower() == mb.group(1).lower() and (
                "(reda" in a.lower() or "(reda" in b.lower()):
            return True
    return False


def html_to_text(html: str) -> str:
    """Converte a página do Planalto em texto corrido, só com a redação
    vigente de cada trecho (históricas tachadas fora)."""
    soup = BeautifulSoup(html, "lxml")
    # S-551: comentario HTML e NavigableString e o solto (fora
    # de bloco) entrava como linha da lei; nota interna da
    # pagina nao e texto vigente.
    for comentario in soup.find_all(
            string=lambda t: isinstance(t, Comment)):
        comentario.extract()
    # S-563: ler as classes ocultas/tachadas da folha <style>
    # antes de descarta-la; so o inline era aplicado.
    (classes_sem_display, ids_sem_display), \
        (classes_invisiveis, ids_invisiveis), classes_tachadas, \
        (classes_transparentes, ids_transparentes), \
        (classes_fonte_zero, ids_fonte_zero), \
        (classes_cor_transparente, ids_cor_transparente), \
        (classes_escala_zero, ids_escala_zero), \
        (classes_giro_perfil, ids_giro_perfil), \
        (classes_filtro_zero, ids_filtro_zero), \
        (classes_clip_total, ids_clip_total), \
        (classes_clip_rect, ids_clip_rect), \
        ((classes_dimensao_v, ids_dimensao_v),
         (classes_dimensao_h, ids_dimensao_h)), fora_tela = \
        _classes_css_ocultas_tachadas(soup)
    # S-389: head/title/template/iframe/svg nao sao texto da lei
    # (o fallback get_text vazava o <title>); oculto por
    # display/visibility/hidden tambem nao e texto vigente.
    for tag in soup(["script", "style", "noscript", "head",
                     "template", "iframe", "svg"]):
        tag.decompose()
    for tag in list(soup.find_all(True)):
        if tag.attrs is None or tag.parent is None:
            continue  # ja removido junto com um ancestral
        estilo = _estilo_inline(tag)
        estilo_bruto = re.sub(
            r"/\*.*?\*/", "",
            (tag.get("style") or "").lower(), flags=re.S)
        classes = set(tag.get("class") or [])
        # inline que reexibe vence a classe (especificidade)
        oculta_classe = (
            bool(classes & classes_sem_display
                 or tag.get("id") in ids_sem_display)
            and not ("display:" in estilo
                     and "display:none" not in estilo)) or (
            bool(classes & classes_invisiveis
                 or tag.get("id") in ids_invisiveis)
            and "visibility:visible" not in estilo) or (
            # S-610: opacity:0 por classe/id; inline com
            # opacidade nao-zero reexibe e vence, igual display
            bool(classes & classes_transparentes
                 or tag.get("id") in ids_transparentes)
            and not ("opacity:" in estilo
                     and not _OPACIDADE_ZERO_RE.search(estilo))) or (
            # S-647: font-size:0/color:transparent por classe/id;
            # inline com fonte/cor normais reexibe e vence
            bool(classes & classes_fonte_zero
                 or tag.get("id") in ids_fonte_zero)
            and not ("font-size:" in estilo
                     and not _FONTE_ZERO_RE.search(estilo))) or (
            bool(classes & classes_cor_transparente
                 or tag.get("id") in ids_cor_transparente)
            and not (re.search(
                r"(?<![-\w])(?:color|-webkit-text-fill-color|"
                r"text-fill-color):", estilo)
                     and not _COR_TRANSPARENTE_RE.search(estilo))) or (
            # S-708: escala zero por classe/id; inline com
            # escala normal reexibe e vence, igual fonte
            bool(classes & classes_escala_zero
                 or tag.get("id") in ids_escala_zero)
            and not (("transform:" in estilo
                      or re.search(r"(?<![-\w])scale:", estilo))
                     and not _ESCALA_ZERO_RE.search(estilo))) or (
            # S-870: giro de perfil por classe/id; so inline
            # da mesma propriedade (rotate) reexibe e vence --
            # transform inline compoe e nao desfaz o rotate
            bool(classes & classes_giro_perfil
                 or tag.get("id") in ids_giro_perfil)
            and not (re.search(r"(?<![-\w])rotate:", estilo)
                     and not _GIRO_PERFIL_RE.search(estilo))) or (
            # S-720: filter:opacity(0) por classe/id; inline
            # com filtro normal reexibe e vence, igual escala
            bool(classes & classes_filtro_zero
                 or tag.get("id") in ids_filtro_zero)
            and not (re.search(
                r"(?<![-\w])(?:-webkit-)?filter:", estilo)
                     and not _FILTRO_OPACIDADE_ZERO_RE.search(
                         estilo))) or (
            # S-732: clip-path total por classe/id; inline
            # com recorte normal reexibe e vence, igual filtro
            bool(classes & classes_clip_total
                 or tag.get("id") in ids_clip_total)
            and not (re.search(
                r"(?<![-\w])(?:-webkit-)?clip-path:", estilo)
                     and not _clip_path_total(estilo, estilo_bruto))) or (
            # S-771: clip:rect(0,0,0,0) por classe/id; inline
            # com clip normal (clip:auto) reexibe e vence
            bool(classes & classes_clip_rect
                 or tag.get("id") in ids_clip_rect)
            and not (re.search(r"(?<![-\w])clip:", estilo)
                     and not _clip_rect_zero(estilo))) or (
            # S-822: dimensao zero + overflow hidden por
            # classe/id; inline do mesmo eixo reexibe e vence
            bool(classes & classes_dimensao_v
                 or tag.get("id") in ids_dimensao_v)
            and not _reexibe_dimensao(estilo, "v")) or (
            bool(classes & classes_dimensao_h
                 or tag.get("id") in ids_dimensao_h)
            and not _reexibe_dimensao(estilo, "h")) or (
            # S-834: fora da tela por classe/id; inline do
            # mesmo mecanismo reexibe e vence
            any(bool(classes & cs or tag.get("id") in ids)
                and not _reexibe_fora(estilo, mecanismo)
                for mecanismo, (cs, ids)
                in zip(_MECANISMOS_FORA, fora_tela)))
        if tag.has_attr("hidden") or "display:none" in estilo \
                or "visibility:hidden" in estilo \
                or "visibility:collapse" in estilo \
                or _OPACIDADE_ZERO_RE.search(estilo) \
                or _FONTE_ZERO_RE.search(estilo) \
                or _COR_TRANSPARENTE_RE.search(estilo) \
                or _ESCALA_ZERO_RE.search(estilo) \
                or _GIRO_PERFIL_RE.search(estilo) \
                or _FILTRO_OPACIDADE_ZERO_RE.search(estilo) \
                or _clip_path_total(estilo, estilo_bruto) \
                or _clip_rect_zero(estilo) \
                or _dimensao_zero_oculta(estilo) \
                or _fora_da_tela(estilo) \
                or oculta_classe:
            tag.decompose()
    # S-659: popover (auto/manual/hint) tambem nasce oculto --
    # sem showPopover o navegador nao exibe nada, igual ao
    # dialog sem open; display inline que reexibe vence a
    # regra do navegador e o trecho segue valendo.
    for tag in soup.find_all(attrs={"popover": True}):
        estilo = _estilo_inline(tag)
        if "display:" in estilo and "display:none" not in estilo:
            continue
        tag.decompose()
    # S-634: estado tambem oculta -- <details> sem open so
    # exibe o primeiro <summary> e <dialog> sem open nao exibe
    # nada; o conteudo fechado nao e texto vigente (e nao pode
    # fazer o marcador de lei completa valer). Abertos ficam.
    for tag in soup.find_all("dialog"):
        if not tag.has_attr("open"):
            tag.decompose()
    for tag in soup.find_all("details"):
        if tag.has_attr("open"):
            continue
        resumo = tag.find("summary", recursive=False)
        for filho in list(tag.children):
            if filho is not resumo:
                filho.extract()
    _remover_revogados(soup, classes_tachadas)
    for br in soup.find_all("br"):
        br.replace_with("\x02")
    # S-389: th/caption (anexo em tabela), dt/dd, blockquote e
    # section/article/main com texto direto sumiam fora da lista.
    _blocos = ["p", "h1", "h2", "h3", "h4", "h5", "h6", "li", "div",
               "td", "th", "caption", "dt", "dd", "blockquote",
               "pre", "section", "article", "main", "address",
               "figcaption", "summary"]
    blocks = soup.find_all(_blocos)
    # S-394: texto solto fora de bloco (direto no body/ul, caput de
    # div com <li> dentro) sumia quando a pagina tinha blocos.
    # Percorre a arvore na ordem: bloco-folha emite e pula a
    # subarvore; texto fora de bloco-folha acumula como linha
    # propria. Navegacao/rodape/formulario nao sao texto da lei.
    _folhas = {id(b) for b in blocks
               if not b.find(_blocos + ["table"])}
    _fora = {"nav", "header", "footer", "aside", "form", "button",
             "select", "textarea", "input", "label"}
    lines, _solto = [], []

    def _fecha_solto():
        if _solto:
            txt = re.sub(r"\s+", " ",
                         " ".join(_solto).replace("\xa0", " ")).strip()
            _solto.clear()
            if txt:
                lines.append(txt)

    def _anda(node):
        if isinstance(node, NavigableString):
            for k, part in enumerate(str(node).split("\x02")):
                if k:
                    _fecha_solto()
                if part.strip():
                    _solto.append(part)
            return
        if node.name in _fora:
            _fecha_solto()
            return
        if id(node) in _folhas:
            _fecha_solto()
            # cada bloco é UM parágrafo lógico: as quebras de linha
            # do HTML fonte viram espaço, só o <br> separa
            for part in node.get_text(" ").split("\x02"):
                txt = re.sub(r"\s+", " ",
                             part.replace("\xa0", " ")).strip()
                if txt:
                    lines.append(txt)
            return
        for filho in node.children:
            _anda(filho)

    _anda(soup.body or soup)
    _fecha_solto()
    if not lines:
        lines = [re.sub(r"\s+", " ", l).strip() for l in soup.get_text("\n").split("\n") if l.strip()]
    # remove linhas consecutivas repetidas e junta fragmentos restantes
    out = []
    for l in lines:
        if "{{" in l or "}}" in l:
            continue  # resíduo de template da página (corpus ENFAM)
        if l.startswith("Para visualizar a jurisprudência"):
            continue  # cabeçalho do corpus ENFAM, não é texto da lei
        if not out or out[-1] != l:
            out.append(l)
    # S-395: entidade dupla tipografica (&amp;sect; na fonte) chega
    # como &sect; apos o parser; literal &amp;/&lt; fica como esta
    from .normalize import decodifica_entidade_tipografica
    texto = decodifica_entidade_tipografica(
        limpar_historico_texto(reflow_text("\n".join(out)))
    ).replace("\xa0", " ")
    # corpus ENFAM: cabeçalho/rodapé de jurisprudência colados no texto
    texto = texto.replace("Estatuto da Criança e do Adolescente topo IR ", "")
    corte = texto.find("Controle de Constitucionalidade Súmula Vinculante")
    if corte > 0:
        texto = texto[:corte].rstrip()
    return texto


def texto_com_residuo(content: str) -> bool:
    """Cópia guardada com resíduo de template da fonte reserva (ENFAM):
    tratada como vencida para baixar de novo já limpa."""
    return bool(content) and ("{{" in content or "Para visualizar a jurisprudência" in content or "Posicionamentos isolados do STJ" in content)

def fetch_law_text(url: str, marker: str = "", key: str = "") -> str:
    """Baixa da fonte principal; se vier incompleta (sem o marcador),
    tenta as fontes reserva oficiais da norma antes de desistir."""
    erros = []
    quebrado = ""
    for alvo in [url] + [u for u in FONTES_RESERVA.get(key, []) if u != url]:
        try:
            raw = _baixar_bytes(alvo)
            if raw[:4] == b"%PDF":
                text = _pdf_to_text(raw)
            else:
                text = html_to_text(_decodificar(raw))
            if len(text) < 500:
                raise ValueError("texto vazio ou curto demais")
            if marker and not marker_present(marker, text):
                raise ValueError(f"incompleto (não achei '{marker}')")
            if texto_quebrado(text):
                # S-075: fonte com � não vence fonte reserva limpa;
                # guarda como último recurso para não perder a lei.
                quebrado = quebrado or text
                erros.append(f"{alvo}: texto com caractere quebrado")
                continue
            return text
        except Exception as exc:
            erros.append(f"{alvo}: {exc}")
    # Reserva embutida (texto oficial do Planalto guardado no repo):
    # o Planalto fecha a conexão de forma intermitente para o servidor
    # e, sem cache, a Lei 14.133 simplesmente não abria. A fonte
    # principal continua sendo tentada primeiro a cada refresh.
    reserva = os.path.join(os.path.dirname(__file__), "..", "data",
                           f"lei-{key[1:] if key.startswith('l') else key}-reserva.txt")
    if key and os.path.exists(reserva):
        with open(reserva, encoding="utf-8") as fh:
            text = fh.read()
        if len(text) > 500 and marker_present(marker, text) \
                and not texto_quebrado(text):
            return text
    if quebrado:
        return quebrado
    raise ValueError("Não consegui o texto completo em nenhuma fonte oficial. "
                     + " | ".join(erros))
