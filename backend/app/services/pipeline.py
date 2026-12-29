"""Decide como ler as questões de um arquivo: leitor automático (grátis) e,
se ele não der conta e houver chave configurada, leitura por IA."""
import re
import unicodedata
from pathlib import Path

from ..config import settings
from . import ai_extract
from .ingestion import IMAGE_SUFFIXES, extract_text, image_for_ai, pdf_page_images, scanned_pdf_pages
from .parsing import parse_questions
from . import pdf_layout

MAX_AI_PAGES = 60


_HAS_KEY = re.compile(r"gabarito|resposta\s*:|respostas?\s+corretas?|\bgab\.?\s*[:\-]", re.IGNORECASE)


def _good(parsed: dict, text: str) -> bool:
    """O leitor automático deu conta? Se achou questões e o arquivo nem tem gabarito
    escrito, chamar a IA só gasta minutos: ela também não vai achar resposta."""
    found = parsed["found"]
    if found == 0:
        return False
    if parsed["with_answer"] >= 0.8 * found:
        return True
    return not _HAS_KEY.search(text or "")


def _better(a: dict, b: dict) -> bool:
    # S-241: sem perder questao. O lexicografico antigo
    # (with_answer, found) fazia 1 questao da IA com gabarito
    # substituir 10 do leitor automatico, sem aviso.
    return a["found"] >= b["found"] and \
        (a["with_answer"], a["found"]) > (b["with_answer"], b["found"])


def _norm_stmt(q: dict) -> str:
    s = unicodedata.normalize("NFKD", str(q.get("statement") or ""))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _completar_com_leitor(ai: dict, heur: dict) -> tuple[dict, int]:
    """IA achou mais gabaritos mas menos questoes: completa com
    as do leitor que ela nao leu (sem gabarito inventado; vao
    para a Curadoria), para a importacao nao perder o arquivo."""
    lidas = [_norm_stmt(q) for q in ai["questions"]]
    extras = []
    extras_vistos: set = set()
    for q in heur["questions"]:
        n = _norm_stmt(q)
        # S-479: extra repetido do proprio leitor entrava duas
        # vezes (a guarda abaixo so comparava com as da IA).
        # Enunciado vazio nao deduplica, padrao banco (S-289).
        if n and n in extras_vistos:
            continue
        # S-269: contencao so e a mesma questao se o lado menor for
        # quase o enunciado inteiro (>=40 e >=80% do maior). Tronco
        # comum contido em questoes distintas apagava as distintas.
        if n and any(n == m or (min(len(n), len(m)) >= 40
                                and min(len(n), len(m)) >= 0.8 * max(len(n), len(m))
                                and (n in m or m in n))
                     for m in lidas if m):
            continue
        if n:
            extras_vistos.add(n)
        extras.append(q)
    questoes = list(ai["questions"]) + extras
    return {"questions": questoes, "found": len(questoes),
            "with_answer": sum(1 for q in questoes if q.get("correct")),
            "with_explanation": sum(1 for q in questoes
                                     if q.get("explanation"))}, len(extras)


def extract_questions(text: str, path: Path | None, suffix: str,
                      permitir_ia: bool = True) -> tuple[dict, str, str]:
    """Retorna (resultado, método, aviso)."""
    suffix = (suffix or "").lower()
    heur = parse_questions(text or "")
    has_file = bool(path and Path(path).exists())
    if suffix == ".pdf" and has_file and pdf_layout.looks_like_layout_pdf(Path(path)):
        # PDF "impresso" de site de questões: letras e gabarito são desenho, não texto.
        # O leitor de layout separa questão de resolução comentada e acha o gabarito
        # nas resoluções; o leitor de texto, nesse formato, confunde resolução com questão.
        from .ingestion import _ocr_lang
        lay = pdf_layout.parse_layout_pdf(Path(path), ocr_lang=_ocr_lang())
        # questão com gabarito vale mais: só prefere o texto se ele achar bem mais
        if lay["found"] >= 3 and lay["found"] + 2 * lay["with_answer"] >= heur["found"] + 2 * heur["with_answer"]:
            sem = lay["found"] - lay["with_answer"]
            warn = ("Neste PDF impresso, parte das resoluções não está no arquivo ou não deu para "
                    "ligar com segurança à questão (páginas puladas na impressão); nesses casos o "
                    "gabarito não é chutado.") if sem else ""
            return lay, "leitor de layout", warn
    # P0.2: visitante importa sem gastar cota de IA (só leitor automático)
    mode = (settings.ai_mode or "auto").lower() if permitir_ia else "never"
    if mode == "never" or not ai_extract.available():
        return heur, "leitor automático", ""
    is_image = suffix in IMAGE_SUFFIXES
    if mode == "auto" and _good(heur, text) and not is_image:
        return heur, "leitor automático", ""
    aviso_corte = ""
    try:
        if is_image and has_file:
            ai = ai_extract.extract_from_images([image_for_ai(Path(path))])
        elif suffix == ".pdf" and has_file:
            scanned = scanned_pdf_pages(Path(path))
            import fitz
            with fitz.open(path) as _doc:  # S-119: fecha o PDF
                total = len(_doc)
            if scanned and len(scanned) >= total / 2:
                if total > MAX_AI_PAGES:
                    # S-119 (M18): corte avisado, nao silencioso.
                    aviso_corte = (
                        f"Este PDF tem {total} páginas e a leitura "
                        f"por IA leu só as primeiras {MAX_AI_PAGES}; "
                        "questões do restante podem ter ficado de "
                        "fora. Se faltar alguma, importe o restante "
                        "do arquivo separado.")
                pages = list(range(min(total, MAX_AI_PAGES)))
                ai = ai_extract.extract_from_images(pdf_page_images(Path(path), pages))
            else:
                ai = ai_extract.extract_from_text(text)
        else:
            ai = ai_extract.extract_from_text(text)
    except Exception as exc:
        if has_file and suffix == ".pdf" and len((text or "").strip()) < 200:
            # o OCR foi pulado porque a IA ia ler as imagens; como ela falhou, faz o OCR agora
            heur = parse_questions(extract_text(Path(path), suffix, ocr=True))
        return heur, "leitor automático", f"A leitura por IA falhou ({exc}); usei o leitor automático."
    metodo_ia = "IA (" + ("Gemini" if ai_extract.provider() == "gemini"
                          else "Claude") + ")"
    if _better(ai, heur) or (mode == "always" and ai["found"]
                             and ai["found"] >= heur["found"]):
        return ai, metodo_ia, aviso_corte
    if ai["found"] and ai["with_answer"] > heur["with_answer"]:
        # Mais gabaritos, menos questoes: nao substitui perdendo
        # o resto; completa com o leitor e avisa (S-241).
        completo, extras = _completar_com_leitor(ai, heur)
        aviso = (f"A leitura por IA achou {ai['found']} de "
                 f"{heur['found']} questões; completei com {extras} "
                 "do leitor automático sem gabarito (vão para a "
                 "Curadoria) para não perder questão do arquivo.")
        return completo, metodo_ia, (aviso_corte + " " + aviso).strip()
    return heur, "leitor automático", ""
