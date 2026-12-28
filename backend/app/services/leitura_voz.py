"""Leitura em áudio das questões (narrador neutro, server-side).

O áudio é gerado no servidor com voz neural pt-BR clara e profissional
(edge-tts, gratuito, sem chave), igual em qualquer aparelho. A voz do
aparelho (speechSynthesis) não é usada: a qualidade varia demais entre
celulares. Se a síntese falhar, a interface mostra aviso honesto e o
estudo segue normalmente pela leitura na tela.

Cache no Supabase (tabela existente, via DATABASE_URL): revisitar a
questão não sintetiza de novo, nem depois de redeploy. Tamanho total
limitado, com limpeza dos áudios menos usados recentemente.
"""
import asyncio
import hashlib
import logging
import os
import re
from datetime import datetime

VOZ_EDGE = "pt-BR-FranciscaNeural"  # narradora pt-BR clara e neutra
VERSAO_VOZ = "leitura-1"            # entra na chave do cache
RITMO_EDGE = "-2%"                  # leitura pausada e inteligível
MAX_CHARS = 6000
TIMEOUT_S = 30
def _cache_max_bytes() -> int:
    # S-155 (L6): variavel invalida nao derruba o processo no import;
    # ausente/invalida/<=0 volta ao padrao, absurda ganha teto.
    try:
        mb = int(os.environ.get("LEITURA_CACHE_MAX_MB", "60"))
    except (TypeError, ValueError):
        mb = 60
    if mb <= 0:
        mb = 60
    return min(mb, 10240) * 1024 * 1024


CACHE_MAX_BYTES = _cache_max_bytes()

_ABREVIATURAS = [
    # S-180: sem distinguir caixa — "Art." no inicio da frase e a forma
    # mais comum no enunciado; "Lei n. 8.112"/"Lei No 8.112" idem.
    (r"(?i:\barts\.\s*)", "artigos "),
    (r"(?i:\bart\.\s*)", "artigo "),
    (r"§\s*(\d+)\s*[ºo]?", r"parágrafo \1"),
    # S-282: paragrafo unico/inciso/alinea/folhas nao expandiam
    (r"§\s*único", "parágrafo único"),
    (r"(?i:\binc\.\s*)", "inciso "),
    (r"(?i:\bfls\.\s*)", "folhas "),
    (r"(?i:\bpág\.\s*)", "página "),
    (r"(?i:\bn(?:º|o\.|\.)\s*)", "número "),
    (r"\bCF/88\b", "Constituição Federal de 1988"),
    (r"\bCF\b", "Constituição Federal"),
    (r"\bLC\s*(\d)", r"Lei Complementar \1"),
    (r"\bEC\s*(\d)", r"Emenda Constitucional \1"),
    (r"\bCDC\b", "Código de Defesa do Consumidor"),
    (r"\bECA\b", "Estatuto da Criança e do Adolescente"),
    (r"\bLBI\b", "Lei Brasileira de Inclusão"),
    (r"\bDPE-PB\b", "Defensoria Pública da Paraíba"),
]


def preparar_texto(texto: str) -> str:
    """Texto falável: sem markdown, abreviaturas expandidas."""
    t = re.sub(r"[*_`#>]+\s*", " ", texto or "")
    t = re.sub(r"\s+", " ", t).strip()
    for padrao, troca in _ABREVIATURAS:
        t = re.sub(padrao, troca, t)
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) > MAX_CHARS:
        # S-282: corte seco em 6000 partia palavra/frase no meio e
        # a leitura terminava truncada sem aviso. Corta na ultima
        # frase completa dentro do teto (ou ultima palavra).
        corte = t[:MAX_CHARS]
        fim = max(corte.rfind(". "), corte.rfind("! "), corte.rfind("? "))
        if fim > MAX_CHARS // 2:
            t = corte[:fim + 1]
        else:
            t = corte.rsplit(" ", 1)[0]
    return t


def _hash(chave: str) -> str:
    # S-392: ritmo entra na chave; mudar RITMO_EDGE sem trocar
    # VERSAO_VOZ servia audio sintetizado no ritmo antigo.
    return hashlib.sha256(
        f"{VERSAO_VOZ}:{VOZ_EDGE}:{RITMO_EDGE}:{chave}".encode("utf-8")
    ).hexdigest()


# S-404: so media_type de audio conhecido e servido/gravado.
# Prefixo "audio/" nao basta: linha legada com
# "audio/mpeg\r\nX-Evil: 1" ia crua para o Content-Type.
_MEDIA_AUDIO = {"audio/mpeg", "audio/ogg", "audio/wav", "audio/x-wav",
                "audio/mp4", "audio/aac", "audio/webm"}


def _media_audio(media) -> str:
    m = media.strip().lower() if isinstance(media, str) else ""
    return m if m in _MEDIA_AUDIO else "audio/mpeg"


def _cache_buscar(chave: str) -> tuple[bytes, str] | None:
    from ..database import SessionLocal
    from ..models import LeituraAudioCache

    with SessionLocal() as db:
        linha = db.get(LeituraAudioCache, _hash(chave))
        if linha is None or not linha.dados or len(linha.dados) < 1000:
            return None
        audio = bytes(linha.dados)
        # S-392/S-404: media_type gravado nao e servido cru (linha
        # com "text/html" servia os bytes como HTML e prefixo
        # "audio/" com CRLF injetava cabecalho); so whitelist vale.
        media = _media_audio(linha.media_type)
        linha.tamanho = len(audio)
        linha.ultimo_uso = datetime.utcnow()
        db.commit()
        return audio, media


def _cache_guardar(chave: str, audio: bytes, media: str) -> None:
    from sqlalchemy import func
    from ..database import SessionLocal
    from ..models import LeituraAudioCache

    with SessionLocal() as db:
        h = _hash(chave)
        linha = db.get(LeituraAudioCache, h)
        if linha is None:
            linha = LeituraAudioCache(hash=h)
            db.add(linha)
        linha.media_type = _media_audio(media)  # S-404: grava saneado
        linha.tamanho, linha.dados = len(audio), audio
        linha.ultimo_uso = datetime.utcnow()
        db.commit()
        # S-392: conta os bytes reais, nao a coluna tamanho (linha
        # legada com tamanho=0/errado nao contava e o cache real
        # passava do teto sem limpar nada).
        tam_real = func.coalesce(func.length(LeituraAudioCache.dados), 0)
        total = db.query(func.coalesce(func.sum(tam_real), 0)).scalar() or 0
        if total > CACHE_MAX_BYTES:
            antigos = (db.query(LeituraAudioCache.hash, tam_real)
                       .filter(LeituraAudioCache.hash != h)
                       .order_by(LeituraAudioCache.ultimo_uso
                                 .asc().nulls_first()).all())
            for hash_antigo, tamanho in antigos:
                if total <= CACHE_MAX_BYTES:
                    break
                db.query(LeituraAudioCache).filter_by(hash=hash_antigo).delete()
                total -= tamanho or 0
            if total > CACHE_MAX_BYTES:
                # Audio unico maior que o teto: nao fica guardado
                # acima do limite (o audio ja foi servido; so nao
                # entra no cache). Eviccao de cache, nao de dados.
                db.query(LeituraAudioCache).filter_by(hash=h).delete()
            db.commit()


async def _sintetizar_edge(texto: str) -> bytes:
    import edge_tts  # import tardio: só quando a leitura é pedida

    partes = [p.strip() for p in re.split(r"(?<=[.!?])\s+", texto) if p.strip()]
    blocos, atual = [], ""
    for parte in partes:
        if len(atual) + len(parte) + 1 > 1200 and atual:
            blocos.append(atual)
            atual = parte
        else:
            atual = f"{atual} {parte}".strip()
    if atual:
        blocos.append(atual)

    pedacos: list[bytes] = []
    for bloco in blocos:
        comunicador = edge_tts.Communicate(
            bloco, VOZ_EDGE, rate=RITMO_EDGE,
            proxy=os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") or None,
        )
        async for trecho in comunicador.stream():
            if trecho["type"] == "audio":
                pedacos.append(trecho["data"])
    audio = b"".join(pedacos)
    if len(audio) < 1000:
        raise RuntimeError("síntese devolveu áudio vazio")
    return audio


async def ler_texto(texto_bruto: str) -> tuple[bytes, str]:
    """Lê o texto informado. Devolve (áudio, media_type)."""
    texto = preparar_texto(texto_bruto)
    if not texto:
        raise ValueError("texto vazio")
    try:
        em_cache = await asyncio.to_thread(_cache_buscar, texto)
    except Exception:
        logging.exception("Cache de áudio indisponível; sintetizando")
        em_cache = None
    if em_cache:
        return em_cache
    ultimo_erro: Exception | None = None
    for _tentativa in range(2):
        try:
            audio = await asyncio.wait_for(_sintetizar_edge(texto), timeout=TIMEOUT_S)
            try:
                await asyncio.to_thread(_cache_guardar, texto, audio, "audio/mpeg")
            except Exception:
                logging.exception("Não consegui guardar o áudio no cache")
            return audio, "audio/mpeg"
        except Exception as exc:
            ultimo_erro = exc
            logging.warning("Síntese de leitura falhou: %s", exc)
    raise RuntimeError("não foi possível gerar o áudio de leitura") from ultimo_erro
