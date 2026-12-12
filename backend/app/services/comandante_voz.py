"""Leitura do ENUNCIADO (só o enunciado, sem alternativas) na voz do Comandante Zero (server-side).

A voz do aparelho (speechSynthesis) foi proibida pelo John: saía outra
voz, feia, que não era o comandante. Aqui o áudio é gerado no servidor,
igual em qualquer aparelho: edge-tts, voz masculina pt-BR grave
(pt-BR-AntonioNeural) com pitch reduzido (-15Hz) e ritmo firme (-5%) —
mesma família grave das reações gravadas. Gratuito, sem chave.

Memória (aviso do Render, plano gratuito = 512 MB): a antiga reserva
local Piper foi REMOVIDA. O modelo ONNX (63 MB em disco) + onnxruntime
residente passava de 200 MB de RAM e ficava carregado para sempre no
processo — era o maior consumidor do backend e o provável gatilho do
aviso de memória excedida. Se o edge-tts falhar, a leitura falha com
aviso honesto no painel (botão "Ouvir enunciado" tenta de novo); nunca
sai voz feminina nem voz do aparelho.

Cache no Supabase (tabela comandante_audio_cache, via DATABASE_URL já
existente — sem chave nova): revisitar a questão não sintetiza de novo,
nem depois de redeploy (o disco do Render é efêmero). Limite total de
tamanho com limpeza dos áudios menos usados recentemente.
"""
import asyncio
import hashlib
import logging
import os
import re
from datetime import datetime

VOZ_EDGE = "pt-BR-AntonioNeural"  # masculina pt-BR
PITCH_EDGE = "-15Hz"              # grave e firme, sem soar artificial (John achou -30Hz "engraçado")
VERSAO_VOZ = "voz-3"              # entra na chave do cache: muda a voz, invalida áudios antigos
RITMO_EDGE = "-5%"                # firme, inteligível
MAX_CHARS = 4000
TIMEOUT_S = 25
# Teto do cache no Supabase: enunciado típico gera ~100-300 KB de MP3,
# então 60 MB guardam centenas de leituras sem pesar no plano gratuito.
CACHE_MAX_BYTES = int(os.environ.get("COMANDANTE_CACHE_MAX_MB", "60")) * 1024 * 1024


def limpar_texto(texto: str) -> str:
    texto = re.sub(r"\s+", " ", (texto or "")).strip()
    return texto[:MAX_CHARS]


def _hash(texto: str) -> str:
    return hashlib.sha256(f"{VERSAO_VOZ}:{PITCH_EDGE}:{texto}".encode("utf-8")).hexdigest()


# ------------------------------------------------------- cache no Supabase
def _cache_buscar(texto: str) -> tuple[bytes, str] | None:
    from ..database import SessionLocal
    from ..models import ComandanteAudioCache

    with SessionLocal() as db:
        linha = db.get(ComandanteAudioCache, _hash(texto))
        if linha is None or not linha.dados or len(linha.dados) < 1000:
            return None
        audio, media = bytes(linha.dados), linha.media_type or "audio/mpeg"
        linha.ultimo_uso = datetime.utcnow()
        db.commit()
        return audio, media


def _cache_guardar(texto: str, audio: bytes, media: str) -> None:
    from sqlalchemy import func
    from ..database import SessionLocal
    from ..models import ComandanteAudioCache

    with SessionLocal() as db:
        h = _hash(texto)
        linha = db.get(ComandanteAudioCache, h)
        if linha is None:
            linha = ComandanteAudioCache(hash=h)
            db.add(linha)
        linha.media_type, linha.tamanho, linha.dados = media, len(audio), audio
        linha.ultimo_uso = datetime.utcnow()
        db.commit()
        # Limpeza: passou do teto, apaga os menos usados até voltar ao limite.
        total = db.query(func.coalesce(func.sum(ComandanteAudioCache.tamanho), 0)).scalar() or 0
        if total > CACHE_MAX_BYTES:
            antigos = (db.query(ComandanteAudioCache.hash, ComandanteAudioCache.tamanho)
                       .filter(ComandanteAudioCache.hash != h)
                       .order_by(ComandanteAudioCache.ultimo_uso.asc()).all())
            for hash_antigo, tamanho in antigos:
                if total <= CACHE_MAX_BYTES:
                    break
                db.query(ComandanteAudioCache).filter_by(hash=hash_antigo).delete()
                total -= tamanho or 0
            db.commit()


async def _sintetizar_edge(texto: str) -> bytes:
    import edge_tts  # import tardio: só quando a leitura é pedida

    # Textos longos: divide em frases e concatena os MP3s.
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
            bloco, VOZ_EDGE, pitch=PITCH_EDGE, rate=RITMO_EDGE,
            proxy=os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") or None,
        )
        async for trecho in comunicador.stream():
            if trecho["type"] == "audio":
                pedacos.append(trecho["data"])
    audio = b"".join(pedacos)
    if len(audio) < 1000:
        raise RuntimeError("edge-tts devolveu áudio vazio")
    return audio


async def ler_questao(texto_bruto: str) -> tuple[bytes, str]:
    """Devolve (áudio, media_type). Levanta RuntimeError se a síntese falhar."""
    texto = limpar_texto(texto_bruto)
    if not texto:
        raise ValueError("texto vazio")
    try:
        em_cache = await asyncio.to_thread(_cache_buscar, texto)
    except Exception:
        logging.exception("Cache de leitura do comandante indisponível; sintetizando")
        em_cache = None
    if em_cache:
        return em_cache

    ultimo_erro: Exception | None = None
    for _tentativa in range(2):  # timeout/falha: tenta uma vez de novo
        try:
            audio = await asyncio.wait_for(_sintetizar_edge(texto), timeout=TIMEOUT_S)
            try:
                await asyncio.to_thread(_cache_guardar, texto, audio, "audio/mpeg")
            except Exception:
                logging.exception("Não consegui guardar a leitura no cache do Supabase")
            return audio, "audio/mpeg"
        except Exception as exc:
            ultimo_erro = exc
            logging.warning("Leitura do comandante (edge-tts) falhou: %s", exc)
    raise RuntimeError("não foi possível gerar a leitura") from ultimo_erro
