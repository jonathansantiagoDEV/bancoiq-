"""Leitura do ENUNCIADO (só o enunciado, sem alternativas) na voz do Comandante Zero (server-side).

A voz do aparelho (speechSynthesis) foi proibida pelo John: saía outra
voz, feia, que não era o comandante. Aqui o áudio é gerado no servidor,
igual em qualquer aparelho:

1. Principal: edge-tts, voz masculina pt-BR grave (pt-BR-AntonioNeural)
   com pitch reduzido (-30Hz) e ritmo firme (-5%) — mesma família grave
   das reações gravadas. Gratuito, sem chave.
2. Reserva: Piper local (voz masculina pt-BR "faber"), modelo baixado
   uma vez e guardado em storage/. Só entra se o serviço principal
   falhar; pitch abaixado via taxa de amostragem.

Cache em disco por hash do texto: revisitar a questão não sintetiza de
novo. Nunca devolve voz feminina nem voz do aparelho.
"""
import asyncio
import hashlib
import io
import logging
import os
import re
import threading
import urllib.request
import wave
from pathlib import Path

VOZ_EDGE = "pt-BR-AntonioNeural"  # masculina pt-BR
PITCH_EDGE = "-30Hz"              # mais grave, estilo Comandante Zero
RITMO_EDGE = "-5%"                # firme, inteligível
MAX_CHARS = 4000
TIMEOUT_S = 25

_CACHE_DIR = Path(os.environ.get("COMANDANTE_CACHE_DIR", "storage/comandante-cache"))
_lock = threading.Lock()
_piper_voice = None

_PIPER_BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main/pt/pt_BR/faber/medium"
_PIPER_ARQUIVOS = {
    "voz.onnx": f"{_PIPER_BASE}/pt_BR-faber-medium.onnx",
    "voz.onnx.json": f"{_PIPER_BASE}/pt_BR-faber-medium.onnx.json",
}


def limpar_texto(texto: str) -> str:
    texto = re.sub(r"\s+", " ", (texto or "")).strip()
    return texto[:MAX_CHARS]


def _cache_path(texto: str, ext: str) -> Path:
    h = hashlib.sha256(texto.encode("utf-8")).hexdigest()
    return _CACHE_DIR / f"{h}.{ext}"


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

    audio = b""
    for bloco in blocos:
        comunicador = edge_tts.Communicate(
            bloco, VOZ_EDGE, pitch=PITCH_EDGE, rate=RITMO_EDGE,
            proxy=os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") or None,
        )
        async for trecho in comunicador.stream():
            if trecho["type"] == "audio":
                audio += trecho["data"]
    if len(audio) < 1000:
        raise RuntimeError("edge-tts devolveu áudio vazio")
    return audio


def _garantir_modelo_piper() -> Path:
    pasta = _CACHE_DIR / "piper"
    pasta.mkdir(parents=True, exist_ok=True)
    for nome, url in _PIPER_ARQUIVOS.items():
        destino = pasta / nome
        if destino.exists() and destino.stat().st_size > 1000:
            continue
        tmp = destino.with_suffix(destino.suffix + ".tmp")
        urllib.request.urlretrieve(url, tmp)
        tmp.replace(destino)
    return pasta / "voz.onnx"


def _sintetizar_piper(texto: str) -> bytes:
    global _piper_voice
    with _lock:
        if _piper_voice is None:
            from piper import PiperVoice

            _piper_voice = PiperVoice.load(str(_garantir_modelo_piper()))
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as wav:
            _piper_voice.synthesize_wav(texto, wav)
    # Abaixa o pitch (mais grave) reduzindo a taxa declarada em 15%.
    dados = buffer.getvalue()
    with wave.open(io.BytesIO(dados), "rb") as origem:
        params = origem.getparams()
        frames = origem.readframes(origem.getnframes())
    saida = io.BytesIO()
    with wave.open(saida, "wb") as destino:
        destino.setparams(params)
        destino.setframerate(int(params.framerate * 0.85))
        destino.writeframes(frames)
    return saida.getvalue()


async def ler_questao(texto_bruto: str) -> tuple[bytes, str]:
    """Devolve (áudio, media_type). Levanta RuntimeError se tudo falhar."""
    texto = limpar_texto(texto_bruto)
    if not texto:
        raise ValueError("texto vazio")
    _CACHE_DIR.mkdir(parents=True, exist_ok=True)
    for ext, media in (("mp3", "audio/mpeg"), ("wav", "audio/wav")):
        caminho = _cache_path(texto, ext)
        if caminho.exists() and caminho.stat().st_size > 1000:
            return caminho.read_bytes(), media

    ultimo_erro: Exception | None = None
    for tentativa in range(2):  # timeout/falha: tenta uma vez de novo
        try:
            audio = await asyncio.wait_for(_sintetizar_edge(texto), timeout=TIMEOUT_S)
            _cache_path(texto, "mp3").write_bytes(audio)
            return audio, "audio/mpeg"
        except Exception as exc:  # rede/serviço: cai para a reserva local
            ultimo_erro = exc
            logging.warning("Leitura do comandante (edge-tts) falhou: %s", exc)
    try:
        audio = await asyncio.wait_for(
            asyncio.to_thread(_sintetizar_piper, texto), timeout=120
        )
        _cache_path(texto, "wav").write_bytes(audio)
        return audio, "audio/wav"
    except Exception as exc:
        logging.exception("Leitura do comandante (piper) falhou")
        raise RuntimeError("não foi possível gerar a leitura") from (ultimo_erro or exc)
