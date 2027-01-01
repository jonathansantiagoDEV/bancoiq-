"""Mapas mentais: validação de tipo pela assinatura do arquivo (não só pela
extensão) e regras da biblioteca pessoal do aluno.

Aceitos: PDF e as imagens comuns (JPG, PNG, GIF, WEBP, BMP, SVG, AVIF,
HEIC/HEIF, TIFF, ICO, JPEG XL, JPEG 2000, QOI, PSD, XCF, PBM/PGM/PPM/PAM). O tipo guardado/servido é o detectado no conteúdo;
um PNG renomeado para .jpg entra como PNG. Arquivo que não bate com nenhuma
assinatura conhecida é recusado, mesmo com extensão de imagem.
"""

import re as _re_mod

MAX_MAPA_MB = 15

# S-621: escape CSS ("\75rl(", "@\69mport", "image-\73 et('...'")
# e decodificado pelo navegador antes de valer como
# url()/@import/image-set(); a trava literal nao via o nome
# escapado e o recurso externo carregava. Decodificar os
# escapes e conferir tambem sobre o texto decodificado (mais
# estrito, nunca mais frouxo: as checagens literais seguem).
_ESCAPE_CSS_RE = _re_mod.compile(r"\\([0-9a-f]{1,6})[ \t]?|\\(.)",
                                 _re_mod.S)


def _sem_escapes_css(texto: str) -> str:
    def _troca(m):
        if m.group(2) is not None:
            return m.group(2)
        n = int(m.group(1), 16)
        return chr(n) if 0 < n <= 0x10FFFF else "�"
    return _ESCAPE_CSS_RE.sub(_troca, texto)

# content_type -> (rótulo amigável, extensão canônica)
TIPOS = {
    "application/pdf": ("PDF", "pdf"),
    "image/jpeg": ("JPG", "jpg"),
    "image/png": ("PNG", "png"),
    "image/gif": ("GIF", "gif"),
    "image/webp": ("WEBP", "webp"),
    "image/bmp": ("BMP", "bmp"),
    "image/svg+xml": ("SVG", "svg"),
    "image/avif": ("AVIF", "avif"),
    "image/heic": ("HEIC", "heic"),
    "image/heif": ("HEIF", "heif"),
    "image/tiff": ("TIFF", "tiff"),
    "image/x-icon": ("ICO", "ico"),
    "image/jxl": ("JXL", "jxl"),
    "image/jp2": ("JP2", "jp2"),
    "image/qoi": ("QOI", "qoi"),
    "image/vnd.adobe.photoshop": ("PSD", "psd"),
    "image/x-xcf": ("XCF", "xcf"),
    "image/x-portable-bitmap": ("PBM", "pbm"),
    "image/x-portable-graymap": ("PGM", "pgm"),
    "image/x-portable-pixmap": ("PPM", "ppm"),
    "image/x-portable-anymap": ("PAM", "pam"),
}

FORMATOS_TEXTO = "PDF ou imagem (JPG, PNG, GIF, WEBP, BMP, SVG, AVIF, HEIC/HEIF, TIFF, JXL, JP2, QOI, PSD, XCF, PBM, PGM, PPM, PAM)"


def _tipo_netpbm(dados: bytes) -> str | None:
    """S-871: Netpbm (PBM/PGM/PPM P1-P6, PAM P7) pelo
    cabecalho -- dimensoes/maxval validos e raster com o
    tamanho que o cabecalho promete; texto comecando "P6"
    sem cabecalho/raster valido segue recusado."""
    if len(dados) < 3 or dados[:1] != b"P" \
            or dados[1:2] not in b"1234567" \
            or dados[2:3] not in b" \t\r\n":
        return None
    tipo = chr(dados[1])
    if tipo == "7":
        fim = dados.find(b"ENDHDR")
        if fim < 0:
            return None
        campos = {}
        for linha in dados[:fim].decode("ascii", "ignore").splitlines()[1:]:
            partes = linha.split()
            if len(partes) >= 2:
                campos[partes[0].upper()] = partes[1]
        try:
            largura = int(campos["WIDTH"])
            altura = int(campos["HEIGHT"])
            profundidade = int(campos["DEPTH"])
            maxval = int(campos["MAXVAL"])
        except (KeyError, ValueError):
            return None
        if largura < 1 or altura < 1 or not (1 <= profundidade <= 8) \
                or not (1 <= maxval <= 65535):
            return None
        quebra = dados.find(b"\n", fim)
        if quebra < 0:
            return None
        esperado = largura * altura * profundidade \
            * (2 if maxval > 255 else 1)
        if len(dados) - (quebra + 1) < esperado:
            return None
        return "image/x-portable-anymap"
    # P1-P6: tokens do cabecalho, com comentario "#" ate o
    # fim da linha entre eles
    pos = 2
    tokens = []
    precisa = 2 if tipo in "14" else 3
    while len(tokens) < precisa:
        while pos < len(dados):
            if dados[pos:pos + 1] in b" \t\r\n":
                pos += 1
            elif dados[pos:pos + 1] == b"#":
                quebra = dados.find(b"\n", pos)
                if quebra < 0:
                    return None
                pos = quebra + 1
            else:
                break
        inicio = pos
        while pos < len(dados) \
                and dados[pos:pos + 1] not in b" \t\r\n#":
            pos += 1
        if inicio == pos:
            return None
        tokens.append(dados[inicio:pos])
    if not all(t.isdigit() for t in tokens):
        return None
    largura, altura = int(tokens[0]), int(tokens[1])
    maxval = int(tokens[2]) if precisa == 3 else 1
    if largura < 1 or altura < 1 or not (1 <= maxval <= 65535):
        return None
    canais = 3 if tipo in "36" else 1
    if tipo in "456":  # binario: raster logo apos o cabecalho
        if pos >= len(dados):
            return None
        raster = pos + (2 if dados[pos:pos + 2] == b"\r\n" else 1)
        if tipo == "4":
            esperado = ((largura + 7) // 8) * altura
        else:
            esperado = largura * altura * canais \
                * (2 if maxval > 255 else 1)
        if len(dados) - raster < esperado:
            return None
    elif tipo == "1":  # PBM texto: um bit "0"/"1" por pixel
        bits = sum(1 for b in dados[pos:] if b in b"01")
        if bits < largura * altura:
            return None
    else:  # PGM/PPM texto: um numero por amostra
        amostras = dados[pos:].split()
        if len(amostras) < largura * altura * canais \
                or not all(a.isdigit() and int(a) <= maxval
                           for a in amostras[:largura * altura * canais]):
            return None
    return {"1": "image/x-portable-bitmap",
            "4": "image/x-portable-bitmap",
            "2": "image/x-portable-graymap",
            "5": "image/x-portable-graymap",
            "3": "image/x-portable-pixmap",
            "6": "image/x-portable-pixmap"}[tipo]


def detectar_tipo(dados: bytes) -> str | None:
    """Content-type real a partir dos primeiros bytes, ou None se desconhecido."""
    # S-871: Netpbm valido (P1-P7) era recusado -- exportacao
    # comum do GIMP/ImageMagick sem assinatura binaria, so o
    # cabecalho de texto conferido em _tipo_netpbm. Antes do
    # corte de 12 bytes: um PBM pequeno valido tem menos que
    # isso e a validacao do cabecalho/raster ja e completa.
    netpbm = _tipo_netpbm(dados)
    if netpbm:
        return netpbm
    if len(dados) < 12:
        return None
    if dados.startswith(b"%PDF-"):
        return "application/pdf"
    if dados.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if dados.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if dados.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if dados[:4] == b"RIFF" and dados[8:12] == b"WEBP":
        return "image/webp"
    # S-172 (L17): "BM" solto nao e BMP (texto comecando com BM entrava);
    # cabecalho BMP de verdade tem reservado zerado e offset dos pixels
    # dentro do arquivo.
    if (dados.startswith(b"BM") and len(dados) >= 14
            and dados[6:10] == b"\x00\x00\x00\x00"
            and 14 <= int.from_bytes(dados[10:14], "little") <= len(dados)):
        return "image/bmp"
    if dados.startswith((b"II*\x00", b"MM\x00*")):
        return "image/tiff"
    # S-787: BigTIFF (magic 43, offset de 8 bytes, cabecalho de
    # 16) e a variante 64 bits do TIFF; so o classico (magic
    # 42) casava e o mapa valido era recusado.
    if len(dados) >= 16 and dados.startswith(
            (b"II+\x00\x08\x00\x00\x00", b"MM\x00+\x00\x08\x00\x00")):
        return "image/tiff"
    if dados.startswith(b"\x00\x00\x01\x00"):
        return "image/x-icon"
    # S-811: JPEG XL valido era recusado -- codestream comeca
    # FF 0A e o container tem a assinatura de 12 bytes
    # "....JXL \r\n\x87\n"; nenhuma das duas casava.
    if dados.startswith(b"\xff\x0a") or dados.startswith(
            b"\x00\x00\x00\x0cJXL \x0d\x0a\x87\x0a"):
        return "image/jxl"
    # S-823: JPEG 2000 valido era recusado -- o container tem
    # a assinatura de 12 bytes "....jP  \r\n\x87\n" e o
    # codestream comeca FF 4F FF 51 (SOC+SIZ); nenhuma casava.
    if dados.startswith(b"\xff\x4f\xff\x51") or dados.startswith(
            b"\x00\x00\x00\x0cjP  \x0d\x0a\x87\x0a"):
        return "image/jp2"
    # S-835: QOI valido era recusado -- cabecalho "qoif" +
    # largura/altura (big-endian, nao-zero) + canais 3/4 +
    # colorspace 0/1; texto comecando "qoif" sem cabecalho
    # valido segue recusado.
    if (dados.startswith(b"qoif") and len(dados) >= 14
            and int.from_bytes(dados[4:8], "big") > 0
            and int.from_bytes(dados[8:12], "big") > 0
            and dados[12] in (3, 4) and dados[13] in (0, 1)):
        return "image/qoi"
    # S-847: PSD/PSB valido era recusado -- cabecalho
    # "8BPS" + versao 1/2 + reservado zerado + canais 1-56
    # + altura/largura nao-zero + depth 1/8/16/32 + modo
    # de cor conhecido; texto comecando "8BPS" sem
    # cabecalho valido segue recusado.
    if (dados.startswith(b"8BPS") and len(dados) >= 26
            and int.from_bytes(dados[4:6], "big") in (1, 2)
            and dados[6:12] == b"\x00" * 6
            and 1 <= int.from_bytes(dados[12:14], "big") <= 56
            and int.from_bytes(dados[14:18], "big") > 0
            and int.from_bytes(dados[18:22], "big") > 0
            and int.from_bytes(dados[22:24], "big") in (1, 8, 16, 32)
            and int.from_bytes(dados[24:26], "big")
            in (0, 1, 2, 3, 4, 7, 8, 9)):
        return "image/vnd.adobe.photoshop"
    # S-859: XCF valido era recusado -- cabecalho
    # "gimp xcf " + versao "file"/"v001".."v011" (com NUL)
    # + largura/altura big-endian nao-zero + tipo base
    # 0/1/2 (RGB/cinza/indexado); texto comecando "gimp xcf"
    # sem cabecalho valido segue recusado.
    if (dados.startswith(b"gimp xcf ") and len(dados) >= 26
            and (dados[9:14] == b"file\x00"
                 or (dados[9:10] == b"v"
                     and dados[10:13].isdigit()
                     and 1 <= int(dados[10:13]) <= 11
                     and dados[13] == 0))
            and int.from_bytes(dados[14:18], "big") > 0
            and int.from_bytes(dados[18:22], "big") > 0
            and int.from_bytes(dados[22:26], "big") in (0, 1, 2)):
        return "image/x-xcf"
    if dados[4:8] == b"ftyp":
        marca = dados[8:12]
        if marca in (b"avif", b"avis"):
            return "image/avif"
        # S-772: brands multiview/escalavel do HEIF (heim,
        # heis, hevm, hevs) tambem sao HEIC; so as basicas
        # casavam e a foto valida era recusada como mapa.
        if marca in (b"heic", b"heix", b"hevc", b"hevx",
                     b"heim", b"heis", b"hevm", b"hevs"):
            return "image/heic"
        if marca in (b"mif1", b"mif2", b"msf1", b"heif"):
            # S-799: brand maior generica com a do codec so na
            # lista de compativeis do ftyp ("mif1" maior, "avif"
            # ou "heic" compativel, forma comum de encoder) e
            # AVIF/HEIC, nao HEIF generico. So dentro do box
            # declarado; generica sem codec segue HEIF.
            tamanho = int.from_bytes(dados[:4], "big")
            fim = len(dados) if tamanho in (0, 1) \
                or tamanho > len(dados) else tamanho
            compativeis = {dados[i:i + 4]
                           for i in range(16, fim - 3, 4)}
            if compativeis & {b"avif", b"avis"}:
                return "image/avif"
            if compativeis & {b"heic", b"heix", b"hevc", b"hevx",
                              b"heim", b"heis", b"hevm", b"hevs"}:
                return "image/heic"
            return "image/heif"
    # SVG é texto: aceita com ou sem declaração XML, mas a RAIZ tem
    # que ser <svg (S-288: html com svg dentro virava image/svg+xml)
    # e conteudo ativo e recusado (script/evento/foreignObject/
    # entity/javascript:/href externo) — mapa e imagem, nao programa.
    # S-513: SVG gravado em UTF-16 (com BOM) e valido; decodificar
    # so como UTF-8 intercalava NUL e a raiz <svg nunca casava.
    # A trava de conteudo ativo abaixo vale sobre o texto ja
    # decodificado, igual ao UTF-8.
    if dados[:2] in (b"\xff\xfe", b"\xfe\xff"):
        texto = dados.decode("utf-16", errors="ignore")
    else:
        texto = dados.decode("utf-8", errors="ignore")
    # S-330: o navegador decodifica entidade e remove tab/CR/LF da
    # URL — href="java&#x73;cript:..." e "java<TAB>script:..."
    # passavam do S-313. Checar sobre o texto decodificado e sem
    # esses caracteres (mais estrito, nunca mais frouxo).
    import html as _html
    baixo_todo = _html.unescape(texto).lower()
    # S-464: versao p/ atributo on*: tab/CR/LF viram espaco (sao
    # separador de atributo no parser), nao somem — removendo, o
    # \s antes do on* sumia junto e <svg\tonload= passava.
    baixo_atributos = (baixo_todo.replace("\t", " ")
                       .replace("\r", " ").replace("\n", " "))
    baixo_todo = baixo_todo.replace("\t", "").replace("\r", "").replace("\n", "")
    # S-621: versao com os escapes CSS decodificados, so para
    # as checagens de recurso externo abaixo.
    baixo_css = _sem_escapes_css(baixo_todo) \
        if "\\" in baixo_todo else baixo_todo
    import re as _re
    # S-633: ping e lista de URLs; qualquer item fora de
    # fragmento interno ("#y https://...") recebe o POST.
    _ping_externo = any(
        not url.startswith("#")
        for m in _re.finditer(
            r"[\s/]ping\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s>]+))",
            baixo_atributos)
        for url in (m.group(1) or m.group(2)
                    or m.group(3) or "").split())
    # S-682: attributionsrc tambem e lista de URLs; qualquer
    # item fora de fragmento interno recebe o registro de
    # atribuicao, mesmo com o href interno, igual ao ping.
    _attributionsrc_externo = any(
        not url.startswith("#")
        for m in _re.finditer(
            r"[\s/]attributionsrc\s*=\s*"
            r"(?:\"([^\"]*)\"|'([^']*)'|([^\s>]+))",
            baixo_atributos)
        for url in (m.group(1) or m.group(2)
                    or m.group(3) or "").split())
    # S-658: srcset/imagesrcset e lista de candidatos; qualquer
    # candidato fora de fragmento interno ("#g 1x, https://...
    # 2x") carrega recurso fora do arquivo, igual ao ping.
    _srcset_externo = any(
        candidato.split() and not candidato.split()[0].startswith("#")
        for m in _re.finditer(
            r"[\s/](?:srcset|imagesrcset)\s*=\s*"
            r"(?:\"([^\"]*)\"|'([^']*)'|([^\s>]+))",
            baixo_atributos)
        for candidato in (m.group(1) or m.group(2)
                          or m.group(3) or "").split(","))
    # S-313: @import e url( com esquema ou // carregam CSS/recurso
    # externo; href com qualquer esquema ("https:evil" sem //,
    # data:, file:...) tambem — a trava do S-288 so pegava
    # "(https?:)?//". href interno (#id) e url(#id) seguem aceitos.
    # S-573: prefixo de namespace nao muda o elemento em XML:
    # <x:script xmlns:x=".../svg"> executa igual, e o mesmo
    # vale p/ os elementos HTML ativos do S-526 abaixo.
    if (_re.search(r"<(?:[a-z_][\w.-]*:)?(?:script|foreignobject)"
                   r"(?=[\s/>])", baixo_atributos)
            or "<!entity" in baixo_todo or "javascript:" in baixo_todo
            # S-562: identificador externo do DOCTYPE (SYSTEM/
            # PUBLIC) busca DTD em outro documento, igual ao
            # href relativo do S-538; so o DOCTYPE simples vale.
            or _re.search(r"<!doctype[^>]*\b(?:system|public)\b",
                          baixo_todo)
            or _re.search(r"@import\b", baixo_todo)
            # S-464: "/" antes de atributo tambem e ignorado pelo
            # parser (<svg/onload= executa); separador e espaco ou /
            or _re.search(r"[\s/]on[a-z]+\s*=", baixo_atributos)
            # S-410: <set>/<animate attributeName="on.../href">
            # instala handler/link sem atributo on*/href literal
            # S-695: idem os outros atributos que carregam recurso
            # (src/srcset/ping/attributionsrc/poster/background):
            # a animacao SMIL instala o endereco externo sem
            # atributo literal, mesmo com o href interno.
            # S-707: idem dynsrc/lowsrc/longdesc/data/code/
            # codebase/archive/classid/action/formaction/manifest.
            # S-719: attributeName e QName -- outro prefixo do
            # namespace xlink ("q:href") e a base ("xml:base"/
            # "q:base") instalam o mesmo endereco/base externo
            # sem o nome literal href/xlink:href.
            or _re.search(
                r"attributename\s*=\s*[\"']?\s*(?:on[a-z]+"
                r"|(?:[a-z_][\w.-]*:)?(?:href|base)"
                r"|srcset|imagesrcset|attributionsrc|src|ping|poster"
                r"|background|dynsrc|lowsrc|longdesc|data|code"
                r"|codebase|archive|classid|action|formaction"
                r"|manifest)\b",
                baixo_todo)
            # S-526: elemento HTML ativo dentro do <svg> nao e SVG:
            # <meta refresh> redireciona, <embed>/<img> carregam
            # recurso externo, <form>/<base>/<iframe> executam/
            # navegam. <metadata>/<image> (SVG de verdade) nao
            # casam: exige separador depois do nome. Sobre
            # baixo_atributos, onde tab vira espaco separador.
            or _re.search(
                r"<(?:[a-z_][\w.-]*:)?(?:meta|embed|img|form|input|"
                r"button|base|link|iframe|object|audio|video|source|"
                # S-646: fencedframe incorpora documento externo
                # igual ao iframe e estava fora da lista.
                r"track|frame|frameset|applet|select|textarea|"
                r"fencedframe)"
                r"(?=[\s/>])",
                baixo_atributos)
            # S-646: src tambem carrega recurso fora do arquivo
            # ("<image src='https://...'>", "<use src='outro.svg
            # #a'>", "<bgsound src=...>"); so href/ping/url eram
            # conferidos. So fragmento interno vale, igual href.
            or _re.search(r"[\s/]src\s*=\s*[\"']?\s*(?![#\"'>\s])",
                          baixo_atributos)
            # S-658: background/poster tambem carregam imagem
            # fora do arquivo ("<table background='https://
            # ...'>"); so fragmento interno vale, igual src.
            or _re.search(
                r"[\s/](?:background|poster)\s*=\s*[\"']?\s*"
                r"(?![#\"'>\s])",
                baixo_atributos)
            # S-707: os outros atributos de URL tambem apontam
            # para fora do arquivo (dynsrc/lowsrc/longdesc,
            # data/code/codebase/archive/classid de objeto/
            # applet, action/formaction de envio, manifest de
            # cache); so fragmento interno vale, igual src.
            or _re.search(
                r"[\s/](?:dynsrc|lowsrc|longdesc|data|code|codebase"
                r"|archive|classid|action|formaction|manifest)"
                r"\s*=\s*[\"']?\s*(?![#\"'>\s])",
                baixo_atributos)
            or _srcset_externo
            # S-500: "\\" tambem e separador de URL no navegador:
            # href="\\host", "\/host" e "/\host" sao protocol-
            # relative igual a "//host".
            # S-538: href/url relativo ("externo.png",
            # "outro.svg#x", "/api/...") tambem busca recurso
            # fora do arquivo; so fragmento interno ("#id")
            # vale, o resto (esquema, //, relativo) e recusado.
            # S-550: xml:base troca a base de resolucao e o
            # fragmento interno ("#id") passa a apontar para
            # outro documento, igual ao <base> do S-526.
            # S-731: idem outro prefixo do namespace XML no
            # atributo literal ("q:base=..."), forma do S-719.
            or _re.search(r"[\s/][a-z_][\w.-]*:base\s*=",
                          baixo_atributos)
            or _re.search(r"url\(\s*[\"']?\s*(?![#\"')\s])",
                          baixo_todo)
            # S-597: image-set() com string carrega recurso fora
            # do arquivo sem url(/href ("image-set('https://...'
            # 1x)", inclusive como 2a opcao apos url(#id));
            # image-set(url(#id)...) interno segue aceito.
            # S-609: image()/cross-fade() idem ("image('https://
            # ...')", "cross-fade(url(#id) 50%, 'externo.png')",
            # inclusive -webkit-cross-fade); so com fragmento
            # interno seguem aceitos.
            or _re.search(r"(?:image-set|cross-fade|image)"
                          r"\([^;{}]*?[\"']\s*(?!#)",
                          baixo_todo)
            # S-758: var(--x) dentro dessas funcoes carrega a
            # string guardada na custom property ("--x:'https:
            # //...'; image-set(var(--x) 1x)") sem string/url(
            # literais na funcao; o valor da var nao da para
            # conferir aqui, entao a forma e recusada. var()
            # fora delas (fill:var(--x) interno) segue aceita.
            or _re.search(r"(?:image-set|cross-fade|image)"
                          r"\([^;{}]*?var\(",
                          baixo_todo)
            or _re.search(r"(?:href|xlink:href)\s*=\s*[\"']?\s*"
                          r"(?![#\"'>\s])",
                          baixo_todo)
            # S-633: ping do <a> SVG envia POST ao endereco
            # externo ao seguir o link, mesmo com href interno
            # ("#x"); so fragmento interno vale, igual ao href.
            or _ping_externo
            # S-682: attributionsrc idem -- registro de
            # atribuicao ao endereco externo, href interno
            # nao salva; so fragmento interno vale.
            or _attributionsrc_externo
            # S-621: as mesmas checagens de recurso externo
            # sobre o texto com escapes CSS decodificados
            # ("\75rl(https://...)", "@\69mport '...'",
            # "image-\73 et('...' 1x)"); escape para fragmento
            # interno ("\75rl(#g)") segue aceito.
            or _re.search(r"@import\b", baixo_css)
            or _re.search(r"url\(\s*[\"']?\s*(?![#\"')\s])",
                          baixo_css)
            or _re.search(r"(?:image-set|cross-fade|image)"
                          r"\([^;{}]*?[\"']\s*(?!#)",
                          baixo_css)
            or _re.search(r"(?:image-set|cross-fade|image)"
                          r"\([^;{}]*?var\(",
                          baixo_css)):
        return None
    # S-586: sem janela de 8192 -- comentario de cabecalho longo
    # (licenca/metadados do editor) empurrava a raiz <svg> para
    # fora da janela e o mapa valido era recusado.
    inicio = texto.lstrip("\ufeff \t\r\n")
    # pula declaracao XML, doctype simples (sem subconjunto interno)
    # e comentarios ate a raiz
    while True:
        baixo = inicio.lower()
        if baixo.startswith("<?xml"):
            fim = inicio.find("?>")
            if fim < 0:
                return None
            inicio = inicio[fim + 2:].lstrip(" \t\r\n")
        elif baixo.startswith("<!--"):
            fim = inicio.find("-->")
            if fim < 0:
                return None
            inicio = inicio[fim + 3:].lstrip(" \t\r\n")
        elif baixo.startswith("<!doctype"):
            fim = inicio.find(">")
            if fim < 0 or "[" in inicio[:fim]:
                return None
            inicio = inicio[fim + 1:].lstrip(" \t\r\n")
        else:
            break
    baixo = inicio.lower()
    # S-747: raiz prefixada por namespace ("<svg:svg
    # xmlns:svg=...>") e o mesmo elemento svg; so a raiz
    # pelada casava e o mapa valido era recusado. As travas
    # de conteudo ativo acima valem igual sobre o arquivo.
    if _re.match(r"<(?:[a-z_][\w.-]*:)?svg(?=[\s/>])", baixo):
        return "image/svg+xml"
    return None


def eh_imagem(content_type: str) -> bool:
    return (content_type or "").startswith("image/")


def rotulo(content_type: str) -> str:
    return TIPOS.get(content_type, ("arquivo", ""))[0]
