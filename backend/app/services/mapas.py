"""Mapas mentais: validação de tipo pela assinatura do arquivo (não só pela
extensão) e regras da biblioteca pessoal do aluno.

Aceitos: PDF e as imagens comuns (JPG, PNG, GIF, WEBP, BMP, SVG, AVIF,
HEIC/HEIF, TIFF, ICO). O tipo guardado/servido é o detectado no conteúdo;
um PNG renomeado para .jpg entra como PNG. Arquivo que não bate com nenhuma
assinatura conhecida é recusado, mesmo com extensão de imagem.
"""

MAX_MAPA_MB = 15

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
}

FORMATOS_TEXTO = "PDF ou imagem (JPG, PNG, GIF, WEBP, BMP, SVG, AVIF, HEIC/HEIF, TIFF)"


def detectar_tipo(dados: bytes) -> str | None:
    """Content-type real a partir dos primeiros bytes, ou None se desconhecido."""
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
    if dados.startswith(b"\x00\x00\x01\x00"):
        return "image/x-icon"
    if dados[4:8] == b"ftyp":
        marca = dados[8:12]
        if marca in (b"avif", b"avis"):
            return "image/avif"
        if marca in (b"heic", b"heix", b"hevc", b"hevx"):
            return "image/heic"
        if marca in (b"mif1", b"mif2", b"msf1", b"heif"):
            return "image/heif"
    # SVG é texto: aceita com ou sem declaração XML, mas exige a tag <svg
    inicio = dados[:4096].decode("utf-8", errors="ignore").lstrip("\ufeff \t\r\n")
    # S-172 (L17): <SVG maiusculo e SVG valido; comparar sem caixa.
    baixo = inicio.lower()
    if baixo.startswith(("<svg", "<?xml", "<!doctype svg")) and "<svg" in baixo:
        return "image/svg+xml"
    return None


def eh_imagem(content_type: str) -> bool:
    return (content_type or "").startswith("image/")


def rotulo(content_type: str) -> str:
    return TIPOS.get(content_type, ("arquivo", ""))[0]
