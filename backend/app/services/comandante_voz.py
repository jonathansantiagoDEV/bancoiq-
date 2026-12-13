"""Voz do Comandante Zero (server-side): leitura do ENUNCIADO (só o
enunciado, sem alternativas) e ESCULACHO QUE ENSINA — após o John
assinalar, a correção falada diz a regra certa em tom de bronca, com
cena concreta, a partir do comentário/gabarito da questão (referência:
Tenente Brutus). A correção só é montada depois da resposta; nunca
revela gabarito antes.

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
VERSAO_VOZ = "voz-5"              # entra na chave do cache: muda a voz/texto, invalida áudios antigos
RITMO_EDGE = "-5%"                # firme, inteligível
MAX_CHARS = 4000
TIMEOUT_S = 25
# Teto do cache no Supabase: enunciado típico gera ~100-300 KB de MP3,
# então 60 MB guardam centenas de leituras sem pesar no plano gratuito.
CACHE_MAX_BYTES = int(os.environ.get("COMANDANTE_CACHE_MAX_MB", "60")) * 1024 * 1024


def limpar_texto(texto: str) -> str:
    texto = re.sub(r"\s+", " ", (texto or "")).strip()
    return texto[:MAX_CHARS]


def _hash(chave: str) -> str:
    return hashlib.sha256(f"{VERSAO_VOZ}:{PITCH_EDGE}:{chave}".encode("utf-8")).hexdigest()


# ------------------------------------------------------- cache no Supabase
def _cache_buscar(chave: str) -> tuple[bytes, str] | None:
    from ..database import SessionLocal
    from ..models import ComandanteAudioCache

    with SessionLocal() as db:
        linha = db.get(ComandanteAudioCache, _hash(chave))
        if linha is None or not linha.dados or len(linha.dados) < 1000:
            return None
        audio, media = bytes(linha.dados), linha.media_type or "audio/mpeg"
        linha.ultimo_uso = datetime.utcnow()
        db.commit()
        return audio, media


def _cache_guardar(chave: str, audio: bytes, media: str) -> None:
    from sqlalchemy import func
    from ..database import SessionLocal
    from ..models import ComandanteAudioCache

    with SessionLocal() as db:
        h = _hash(chave)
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


async def _sintetizar_com_cache(chave: str, texto: str) -> tuple[bytes, str]:
    """Cache no Supabase por chave; miss sintetiza e guarda (teto mantido)."""
    try:
        em_cache = await asyncio.to_thread(_cache_buscar, chave)
    except Exception:
        logging.exception("Cache de áudio do comandante indisponível; sintetizando")
        em_cache = None
    if em_cache:
        return em_cache
    ultimo_erro: Exception | None = None
    for _tentativa in range(2):  # timeout/falha: tenta uma vez de novo
        try:
            audio = await asyncio.wait_for(_sintetizar_edge(texto), timeout=TIMEOUT_S)
            try:
                await asyncio.to_thread(_cache_guardar, chave, audio, "audio/mpeg")
            except Exception:
                logging.exception("Não consegui guardar o áudio no cache do Supabase")
            return audio, "audio/mpeg"
        except Exception as exc:
            ultimo_erro = exc
            logging.warning("Síntese do comandante (edge-tts) falhou: %s", exc)
    raise RuntimeError("não foi possível gerar o áudio do comandante") from ultimo_erro


async def ler_questao(texto_bruto: str) -> tuple[bytes, str]:
    """Leitura do enunciado. Devolve (áudio, media_type)."""
    texto = limpar_texto(texto_bruto)
    if not texto:
        raise ValueError("texto vazio")
    return await _sintetizar_com_cache(texto, texto)


# ------------------------------------------------- esculacho que ensina
# Orçamento de fala: erro até ~520 caracteres (~35 s), acerto até ~260
# (~18 s). Comentário longo é resumido por frases, preservando a regra
# e o fundamento legal; comentário ausente/truncado cai para o texto da
# alternativa correta + fundamentação. Nunca inventa regra.
MAX_CHARS_CORRECAO_ERRO = 520
MAX_CHARS_CORRECAO_ACERTO = 260

_ABREVIATURAS_FALA = [
    (r"\bart\.\s*", "artigo "),
    (r"\barts\.\s*", "artigos "),
    (r"§\s*(\d+)\s*[ºo]?", r"parágrafo \1"),
    (r"\bn(?:º|o\.)\s*", "número "),
    (r"\bCF/88\b", "Constituição Federal de 1988"),
    (r"\bCF\b", "Constituição Federal"),
    (r"\bLC\s*(\d)", r"Lei Complementar \1"),
    (r"\bEC\s*(\d)", r"Emenda Constitucional \1"),
    (r"\bCDC\b", "Código de Defesa do Consumidor"),
    (r"\bECA\b", "Estatuto da Criança e do Adolescente"),
    (r"\bLBI\b", "Lei Brasileira de Inclusão"),
    (r"\bDPE-PB\b", "Defensoria Pública da Paraíba"),
]


def _para_fala(texto: str) -> str:
    """Texto legível e falável: sem markdown, abreviatura expandida
    (a leitura tropeçava em 'art. 4º'). O banner mostra este mesmo
    texto, então áudio e tela nunca divergem."""
    t = re.sub(r"[*_`#>]+", " ", texto or "")
    t = re.sub(r"\s+", " ", t).strip()
    for padrao, troca in _ABREVIATURAS_FALA:
        t = re.sub(padrao, troca, t)
    return re.sub(r"\s+", " ", t).strip()


def _frases(texto: str) -> list[str]:
    return [f.strip() for f in re.split(r"(?<=[.!?])\s+", texto or "") if f.strip()]


def _resumir_regra(explicacao: str, fundamento: str, orcamento: int) -> str:
    """Escolhe as frases do comentário que cabem no orçamento,
    priorizando a que traz fundamento legal (artigo/lei/parágrafo)."""
    texto = _para_fala(explicacao)
    texto = re.sub(r"^(gabarito|resposta|alternativa)\s*[:\-]?\s*[A-E]\b[.:\-]?\s*", "", texto, flags=re.I)
    frases = _frases(texto)
    fund0 = _para_fala(fundamento)
    if not frases:
        return f"Fundamento: {fund0.rstrip('.')}." if fund0 else ""
    com_fundamento = [f for f in frases if re.search(r"artigo|parágrafo|lei|constituição|código|estatuto|decreto", f, re.I)]
    ordenadas = com_fundamento + [f for f in frases if f not in com_fundamento]
    escolhidas: list[str] = []
    total = 0
    for frase in ordenadas:
        if total + len(frase) + 1 > orcamento and escolhidas:
            continue
        escolhidas.append(frase if frase.endswith((".", "!", "?")) else frase + ".")
        total += len(frase) + 1
        if total >= orcamento:
            break
    # Volta à ordem original do comentário para não quebrar o raciocínio.
    escolhidas.sort(key=lambda f: frases.index(f.rstrip(".")) if f.rstrip(".") in frases else 99)
    regra = " ".join(escolhidas)
    fund = _para_fala(fundamento)
    if fund and "artigo" not in regra.lower() and fund.lower() not in regra.lower() and len(regra) + len(fund) + 14 <= orcamento + 60:
        regra = f"{regra} Fundamento: {fund.rstrip('.')}."
    return regra.strip()


def montar_texto_correcao(*, acertou: bool, alternativa_escolhida: str,
                          alternativa_correta: str, texto_correta: str,
                          texto_escolhida: str = "", explicacao: str = "",
                          fundamento: str = "", disciplina: str = "",
                          topico: str = "") -> str:
    """Bronca + regra certa + cena concreta (erro) ou elogio curto que
    confirma a regra (acerto). Puro e testável, sem rede nem banco."""
    correta = _para_fala(texto_correta).rstrip(".")
    escolhida = _para_fala(texto_escolhida).rstrip(".")
    tema = _para_fala(topico) or _para_fala(disciplina)
    if acertou:
        regra = _resumir_regra(explicacao, fundamento, 110)
        base = f"Isso, soldado! Alternativa {alternativa_correta}: {correta}."
        if regra and regra.lower() not in base.lower():
            base = f"{base} {regra}"
        fecho = "Grava essa regra e avança, recruta!"
        texto = f"{base} {fecho}"
        if len(texto) > MAX_CHARS_CORRECAO_ACERTO:
            return texto[:MAX_CHARS_CORRECAO_ACERTO].rsplit(" ", 1)[0].rstrip(",;:") + "."
        return texto
    regra = _resumir_regra(explicacao, fundamento, 300)
    abertura = f"Soldado, você marcou a {alternativa_escolhida}"
    if escolhida and len(escolhida) <= 90:
        abertura += f", \"{escolhida}\""
    abertura += ". Errado!"
    meio = f"A correta é a {alternativa_correta}: {correta}."
    partes = [abertura, meio]
    if regra and regra.lower() not in meio.lower():
        partes.append(regra)
    # Cena concreta de quartel amarrada ao tema: é o que fixa a regra.
    if tema:
        partes.append(f"Na prova, viu {tema.lower()}, lembra da bronca de hoje e marca a regra certa, não o chute!")
    else:
        partes.append("Na prova, lembra da bronca de hoje e marca a regra certa, não o chute!")
    texto = " ".join(partes)
    if len(texto) > MAX_CHARS_CORRECAO_ERRO:
        texto = texto[:MAX_CHARS_CORRECAO_ERRO].rsplit(" ", 1)[0].rstrip(",;:") + "."
    return texto


async def corrigir_questao(*, questao_id: int, alternativa_escolhida: str,
                           dados: dict) -> tuple[str, bool, bytes, str]:
    """Monta a correção e sintetiza na voz grave do comandante.

    Cache no Supabase por questão + alternativa escolhida + versão
    (teto de tamanho compartilhado com as leituras). Sob demanda:
    nada é pré-gerado em massa. Devolve (texto, acertou, áudio, media).
    """
    correta = (dados.get("alternativa_correta") or "").strip().upper()
    escolhida = (alternativa_escolhida or "").strip().upper()
    if not correta or escolhida not in "ABCDE":
        raise ValueError("questão sem gabarito ou alternativa inválida")
    acertou = escolhida == correta
    texto = montar_texto_correcao(
        acertou=acertou, alternativa_escolhida=escolhida,
        alternativa_correta=correta, texto_correta=dados.get("texto_correta") or "",
        texto_escolhida=dados.get("texto_escolhida") or "",
        explicacao=dados.get("explicacao") or "",
        fundamento=dados.get("fundamento") or "",
        disciplina=dados.get("disciplina") or "",
        topico=dados.get("topico") or "",
    )
    chave = f"correcao:{VERSAO_VOZ}:q{questao_id}:{escolhida}"
    audio, media = await _sintetizar_com_cache(chave, texto)
    return texto, acertou, audio, media
