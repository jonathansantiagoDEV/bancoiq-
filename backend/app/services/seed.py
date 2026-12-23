"""Seed do acervo auditado (332 questões deduplicadas, classificação v2).

Comportamento (S-090, auditoria G3 — cuidado máximo com dados):
- Mesmo SHA já aplicado (boot/redeploy comum): NADA acontece. Antes o
  código reaplicava os 332 itens a cada subida mesmo com SHA igual:
  sobrescrevia correção manual (disciplina/tópico/enunciado/
  alternativas/gabarito/comentário), forçava needs_review=False,
  limpava legal_basis, ressuscitava questão apagada e apagava as
  tentativas de item que saísse do seed.
- Versão nova do seed (SHA mudou): só insere item faltante e, nas
  questões que já existem, só PREENCHE campo vazio/placeholder
  ("A classificar"/"Não classificado") — nunca sobrescreve valor
  gravado, nunca limpa curadoria/legal_basis, nunca apaga questão
  nem tentativa (item que sai do seed fica no acervo como está).
  Gabarito só é preenchido se estiver vazio; divergência entre o
  gravado e o seed é decisão de quem corrigiu, não do boot.
- Primeira aplicação (nenhum marcador): insere os itens que ainda
  não existem no acervo do dono, sem apagar nada do que já houver
  (antes substituía o acervo inteiro do dono).

Limite honesto: sem registro de exclusões, numa troca de versão do
seed um item apagado à mão e ainda presente no arquivo novo volta
como faltante. No boot comum (mesmo SHA) nada ressuscita.

Para desativar: variável de ambiente SEED_ACERVO=false.
"""
import hashlib
import json
import logging
from pathlib import Path

from sqlalchemy.orm import Session

from ..models import ImportStatus, Question, SourceFile
from . import curadoria

log = logging.getLogger(__name__)

SEED_PATH = Path(__file__).resolve().parent.parent / "data" / "banco-questoes-deduplicado.json"
SEED_NAME = "banco-questoes-deduplicado.json (acervo auditado)"

_PLACEHOLDERS = {"", "a classificar", "não classificado", "não classificada"}


def _load() -> tuple[bytes, list[dict]]:
    raw = SEED_PATH.read_bytes()
    return raw, json.loads(raw.decode("utf-8"))


def _apply_item(q: Question, item: dict) -> None:
    """Preenche questão NOVA a partir do item do seed (só inserção)."""
    alts = item.get("alts") or {}
    q.source_question_number = str(item.get("id") or item.get("num") or "")[:40]
    q.subject = (item.get("disciplina_edital") or "A classificar")[:120]
    q.topic = (item.get("topico") or "Não classificado")[:160]
    q.statement = item.get("enunciado") or ""
    q.option_a = alts.get("A", "")
    q.option_b = alts.get("B", "")
    q.option_c = alts.get("C", "")
    q.option_d = alts.get("D", "")
    q.option_e = alts.get("E", "")
    q.correct_option = item.get("gab")
    q.explanation = item.get("comentario") or ""
    q.legal_basis = ""
    q.answer_verified = bool(item.get("gab"))
    q.needs_review = False
    # Fase 1: o acervo auditado é o material do John, nível médio.
    if not (getattr(q, "nivel", "") or ""):
        q.nivel = "medio"
    if not (getattr(q, "fonte", "") or ""):
        q.fonte = "material_john"
    q.review_reasons = "comentário a revisar" if item.get("comentario_truncado") else ""
    q.original_subject = (item.get("header") or "")[:160]


def _new_question(owner: str, marker_id: int, item: dict) -> Question:
    q = Question(owner_id=owner, source_file_id=marker_id)
    _apply_item(q, item)
    return q


def _vazio(valor) -> bool:
    return (valor or "").strip().lower() in _PLACEHOLDERS


def _preencher_vazios(q: Question, item: dict) -> bool:
    """Versão nova do seed numa questão existente: só preenche campo
    vazio/placeholder. Valor gravado (correção manual ou não) nunca é
    sobrescrito; curadoria e base legal nunca são limpas."""
    alts = item.get("alts") or {}
    mudou = False

    def preencher(campo: str, valor, limite: int | None = None) -> None:
        nonlocal mudou
        if valor and _vazio(getattr(q, campo, "")):
            setattr(q, campo, valor[:limite] if limite else valor)
            mudou = True

    preencher("subject", item.get("disciplina_edital"), 120)
    preencher("topic", item.get("topico"), 160)
    preencher("statement", item.get("enunciado"))
    for letra in "ABCDE":
        preencher(f"option_{letra.lower()}", alts.get(letra, ""))
    preencher("explanation", item.get("comentario"))
    preencher("original_subject", item.get("header"), 160)
    preencher("nivel", "medio")
    preencher("fonte", "material_john")
    if not q.correct_option and item.get("gab"):
        q.correct_option = item["gab"]
        q.answer_verified = True
        mudou = True
    return mudou


def ensure_seed(db: Session, owner: str) -> dict:
    """Garante o acervo auditado sem apagar importações nem progresso."""
    if not SEED_PATH.exists():
        log.warning("Seed não encontrado em %s; acervo mantido como está.", SEED_PATH)
        return {"applied": False, "reason": "arquivo de seed ausente"}
    raw, items = _load()
    digest = hashlib.sha256(raw).hexdigest()

    # Marcadores de seed já aplicados (qualquer versão anterior).
    markers = (
        db.query(SourceFile)
        .filter(SourceFile.owner_id == owner, SourceFile.original_name == SEED_NAME)
        .order_by(SourceFile.id)
        .all()
    )
    current = next((m for m in markers if m.sha256 == digest), None)

    if current is not None:
        # Boot comum: mesma versão já aplicada, não toca em nada —
        # correção manual fica, apagada não ressuscita, tentativa fica.
        total = db.query(Question).filter_by(owner_id=owner).count()
        return {"applied": False, "reason": "seed já aplicado", "total": total}

    if markers:
        # Versão nova do seed: insere faltante, preenche vazio, nunca
        # sobrescreve nem apaga (questão fora do seed novo fica).
        marker = markers[0]
        seed_questions = (
            db.query(Question)
            .filter(Question.owner_id == owner,
                    Question.source_file_id.in_([m.id for m in markers]))
            .all()
        )
        by_number = {q.source_question_number: q for q in seed_questions
                     if q.source_question_number}
        by_key = {curadoria.chave(q.statement, curadoria.opcoes_de(q)): q
                  for q in seed_questions}

        updated = inserted = 0
        for item in items:
            number = str(item.get("id") or item.get("num") or "")[:40]
            q = by_number.get(number)
            if q is None:
                alts = item.get("alts") or {}
                key = curadoria.chave(item.get("enunciado") or "", alts)
                q = by_key.get(key)
            if q is None:
                q = _new_question(owner, marker.id, item)
                db.add(q)
                db.flush()
                inserted += 1
                if number:
                    by_number[number] = q
            else:
                if _preencher_vazios(q, item):
                    updated += 1
                q.source_file_id = marker.id

        # Consolida marcadores antigos no principal com o SHA novo.
        for extra in markers:
            if extra.id != marker.id:
                db.query(Question).filter_by(source_file_id=extra.id).update(
                    {"source_file_id": marker.id}, synchronize_session=False)
                db.delete(extra)
        marker.sha256 = digest
        marker.stored_path = str(SEED_PATH)
        marker.status = ImportStatus.completed
        db.commit()
        total = db.query(Question).filter_by(owner_id=owner).count()
        log.info("Seed novo aplicado sem sobrescrever: %d preenchidas, "
                 "%d inseridas; total do acervo %d (nada apagado).",
                 updated, inserted, total)
        return {"applied": True, "mode": "update_in_place", "updated": updated,
                "inserted": inserted, "removed": 0, "total": total}

    # Primeira aplicação: insere o que falta, sem apagar o acervo que
    # o dono já tiver (importações e progresso intactos).
    existentes = db.query(Question).filter_by(owner_id=owner).all()
    chaves = {curadoria.chave(q.statement, curadoria.opcoes_de(q))
              for q in existentes}
    marker = SourceFile(
        owner_id=owner,
        original_name=SEED_NAME,
        stored_path=str(SEED_PATH),
        mime_type="application/json",
        sha256=digest,
        extracted_text="",
        status=ImportStatus.completed,
    )
    db.add(marker)
    db.flush()

    inserted = 0
    for item in items:
        alts = item.get("alts") or {}
        key = curadoria.chave(item.get("enunciado") or "", alts)
        if key in chaves:
            continue
        q = _new_question(owner, marker.id, item)
        db.add(q)
        chaves.add(key)
        inserted += 1
    db.commit()
    total = db.query(Question).filter_by(owner_id=owner).count()
    log.info("Seed aplicado: %d inseridas, total %d (nada apagado).",
             inserted, total)
    return {"applied": True, "mode": "first_apply", "total": total,
            "inserted": inserted, "replaced": 0, "attempts_restored": 0}
