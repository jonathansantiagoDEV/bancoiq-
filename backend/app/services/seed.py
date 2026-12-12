"""Seed do acervo auditado (332 questões deduplicadas, classificação v2).

Comportamento:
- Primeira aplicação (nenhum seed anterior): substitui o acervo antigo
  pelas questões de ``app/data/banco-questoes-deduplicado.json``,
  preservando respostas de questões com enunciado equivalente.
- Reaplicação por mudança de SHA (ex.: reclassificação v1 -> v2):
  atualiza as questões DO SEED no lugar (mesmo id no banco, respostas e
  progresso preservados) e NÃO toca em questões importadas depois pelo
  usuário (lotes de 1.500 etc.) nem nas respostas delas.
- Mesmo SHA já aplicado: nada acontece, mesmo que o total do acervo
  seja maior que 332 por causa de importações posteriores. Se alguma
  questão do seed tiver sumido, só ela é reinserida.

Para desativar: variável de ambiente SEED_ACERVO=false.
Para reverter em produção: restaure um backup do banco feito antes do
deploy.
"""
import hashlib
import json
import logging
from pathlib import Path

from sqlalchemy.orm import Session

from ..models import Attempt, ImportStatus, Question, SourceFile
from . import curadoria

log = logging.getLogger(__name__)

SEED_PATH = Path(__file__).resolve().parent.parent / "data" / "banco-questoes-deduplicado.json"
SEED_NAME = "banco-questoes-deduplicado.json (acervo auditado)"


def _load() -> tuple[bytes, list[dict]]:
    raw = SEED_PATH.read_bytes()
    return raw, json.loads(raw.decode("utf-8"))


def _apply_item(q: Question, item: dict) -> None:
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
    # Fase 1: o acervo auditado é o material do John, nível médio. Só preenche
    # vazio: se uma questão do seed for reetiquetada depois, o seed não apaga.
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

    if markers:
        marker = current or markers[0]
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
        seen_ids: set[int] = set()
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
            else:
                before = (q.subject, q.topic, q.statement, q.correct_option)
                _apply_item(q, item)
                q.source_file_id = marker.id
                if before != (q.subject, q.topic, q.statement, q.correct_option):
                    updated += 1
            seen_ids.add(q.id)

        # Questões do seed que saíram da nova versão: remove só essas
        # (importações do usuário têm outro source_file_id e ficam).
        removed = 0
        for q in seed_questions:
            if q.id not in seen_ids:
                db.query(Attempt).filter_by(question_id=q.id).delete(
                    synchronize_session=False)
                db.delete(q)
                removed += 1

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
        if current is not None and not (updated or inserted or removed):
            return {"applied": False, "reason": "seed já aplicado", "total": total}
        log.info("Seed atualizado no lugar: %d atualizadas, %d inseridas, "
                 "%d removidas; total do acervo %d (importações preservadas).",
                 updated, inserted, removed, total)
        return {"applied": True, "mode": "update_in_place", "updated": updated,
                "inserted": inserted, "removed": removed, "total": total}

    # Primeira aplicação: substitui o acervo antigo, preservando
    # respostas de questões com enunciado equivalente.
    old_questions = db.query(Question).filter(Question.owner_id == owner).all()
    old_attempts: dict[str, list[dict]] = {}
    for oq in old_questions:
        key = curadoria.chave(oq.statement, curadoria.opcoes_de(oq))
        for a in db.query(Attempt).filter_by(question_id=oq.id).all():
            old_attempts.setdefault(key, []).append(dict(
                owner_id=a.owner_id, selected_option=a.selected_option,
                is_correct=a.is_correct, elapsed_seconds=a.elapsed_seconds,
                timed_out=a.timed_out, created_at=a.created_at))

    old_ids = [q.id for q in old_questions]
    if old_ids:
        db.query(Attempt).filter(Attempt.question_id.in_(old_ids)).delete(
            synchronize_session=False)
        db.query(Question).filter(Question.id.in_(old_ids)).delete(
            synchronize_session=False)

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

    novas: list[tuple[str, Question]] = []
    for item in items:
        q = _new_question(owner, marker.id, item)
        db.add(q)
        novas.append((curadoria.chave(q.statement, curadoria.opcoes_de(q)), q))
    db.flush()

    restored = 0
    for key, q in novas:
        for data in old_attempts.get(key, []):
            db.add(Attempt(question_id=q.id, **data))
            restored += 1
    db.commit()
    log.info("Seed aplicado: %d questões (antes: %d).", len(novas), len(old_ids))
    return {"applied": True, "mode": "first_apply", "total": len(novas),
            "replaced": len(old_ids), "attempts_restored": restored}
