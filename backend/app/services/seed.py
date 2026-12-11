"""Seed do acervo auditado (332 questões deduplicadas).

Na primeira inicialização com esta versão do arquivo, substitui o acervo
antigo pelas questões de ``app/data/banco-questoes-deduplicado.json``.
É idempotente: o marcador é o SHA-256 do JSON guardado num SourceFile;
se o marcador já existe e o acervo tem as 332 questões, nada acontece
(importações feitas depois pelo usuário não são apagadas).

Para desativar: variável de ambiente SEED_ACERVO=false.
Para reverter em produção: restaure um backup do banco feito antes do
deploy (o seed apaga as questões antigas; respostas de questões com o
mesmo enunciado são preservadas e reapontadas para a questão nova).
"""
import hashlib
import json
import logging
from pathlib import Path

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models import Attempt, ImportStatus, Question, SourceFile
from . import curadoria

log = logging.getLogger(__name__)

SEED_PATH = Path(__file__).resolve().parent.parent / "data" / "banco-questoes-deduplicado.json"
SEED_NAME = "banco-questoes-deduplicado.json (acervo auditado)"


def _load() -> tuple[bytes, list[dict]]:
    raw = SEED_PATH.read_bytes()
    return raw, json.loads(raw.decode("utf-8"))


def ensure_seed(db: Session, owner: str) -> dict:
    """Garante o acervo auditado. Retorna um resumo do que fez."""
    if not SEED_PATH.exists():
        log.warning("Seed não encontrado em %s; acervo mantido como está.", SEED_PATH)
        return {"applied": False, "reason": "arquivo de seed ausente"}
    raw, items = _load()
    digest = hashlib.sha256(raw).hexdigest()

    marker = db.query(SourceFile).filter_by(owner_id=owner, sha256=digest).first()
    total_valid = (
        db.query(func.count(Question.id))
        .filter(Question.owner_id == owner, Question.needs_review.isnot(True))
        .scalar()
        or 0
    )
    if marker is not None and total_valid == len(items):
        return {"applied": False, "reason": "seed já aplicado", "total": total_valid}

    # Preserva respostas de questões antigas com enunciado equivalente.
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
        db.query(Attempt).filter(Attempt.question_id.in_(old_ids)).delete(synchronize_session=False)
        db.query(Question).filter(Question.id.in_(old_ids)).delete(synchronize_session=False)

    if marker is None:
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
    else:
        marker.original_name = SEED_NAME
        marker.status = ImportStatus.completed

    novas: list[tuple[str, Question]] = []
    for item in items:
        alts = item.get("alts") or {}
        q = Question(
            owner_id=owner,
            source_file_id=marker.id,
            source_question_number=str(item.get("id") or item.get("num") or "")[:40],
            subject=(item.get("disciplina_edital") or "A classificar")[:120],
            topic=(item.get("topico") or "Não classificado")[:160],
            statement=item.get("enunciado") or "",
            option_a=alts.get("A", ""),
            option_b=alts.get("B", ""),
            option_c=alts.get("C", ""),
            option_d=alts.get("D", ""),
            option_e=alts.get("E", ""),
            correct_option=item.get("gab"),
            explanation=item.get("comentario") or "",
            legal_basis="",
            answer_verified=bool(item.get("gab")),
            needs_review=False,
            review_reasons="comentário a revisar" if item.get("comentario_truncado") else "",
            original_subject=(item.get("header") or "")[:160],
        )
        db.add(q)
        novas.append((curadoria.chave(q.statement, curadoria.opcoes_de(q)), q))
    db.flush()

    # Recria as respostas preservadas nas questões novas equivalentes.
    restored = 0
    for key, q in novas:
        for data in old_attempts.get(key, []):
            db.add(Attempt(question_id=q.id, **data))
            restored += 1
    db.commit()
    log.info("Seed aplicado: %d questões (antes: %d).", len(novas), len(old_ids))
    return {"applied": True, "total": len(novas), "replaced": len(old_ids), "attempts_restored": restored}
