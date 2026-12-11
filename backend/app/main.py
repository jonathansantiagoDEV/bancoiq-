from pathlib import Path
import hashlib
import logging
from fastapi import FastAPI, UploadFile, File, HTTPException, Depends, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import func, cast, Integer
from sqlalchemy.orm import Session
from .config import settings
from .database import Base, engine, get_db
from datetime import datetime, timedelta
from .models import SourceFile, Question, Attempt, ImportStatus, LegalText
from .schemas import ImportOut, QuestionOut, AttemptIn, SourceOut, StatsOut, SubjectStat, TopicError, ErrorQuestion, Notebook, ErrorsOut, LegalSource, GabaritoIn
from .services.ingestion import extract_text, scanned_pdf_pages, ALLOWED_SUFFIXES
from .services.pipeline import extract_questions
from .services import lei_seca, ai_extract, answer_key, saneamento, curadoria, seed

Base.metadata.create_all(bind=engine)
saneamento.garantir_colunas(engine)  # colunas de curadoria (o projeto não usa migrations)
if settings.seed_acervo:
    try:
        from .database import SessionLocal as _SessionLocal
        with _SessionLocal() as _db:
            seed.ensure_seed(_db, "local-dev")
    except Exception:
        logging.exception("Falha ao aplicar o seed do acervo auditado")
app = FastAPI(title="DPE-PB Questões API", version="0.1.0")

# Registrado ANTES do CORS para o erro 500 sair com os cabeçalhos CORS;
# sem isso o navegador só mostra "não foi possível conectar".
@app.middleware("http")
async def show_errors(request, call_next):
    try:
        return await call_next(request)
    except Exception as exc:
        logging.exception("Erro em %s %s", request.method, request.url.path)
        return JSONResponse({"detail": f"Erro no servidor ({type(exc).__name__}). Veja os Logs no Render."}, status_code=500)

app.add_middleware(CORSMiddleware, allow_origins=[o.strip().rstrip("/") for o in settings.cors_origins.split(",") if o.strip()], allow_origin_regex=settings.cors_origin_regex, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)

@app.get("/health")
def health():
    return {"status": "ok", "service": "dpe-pb-questoes"}

OWNER = "local-dev"

def _extract(record: SourceFile) -> None:
    """(Re)extrai o texto do arquivo guardado, se ele ainda existir no disco."""
    path = Path(record.stored_path)
    if not path.exists():
        return
    try:
        # se a IA vai ler as páginas escaneadas como imagem, não faz OCR antes (era trabalho em dobro)
        skip_ocr = False
        if path.suffix.lower() == ".pdf" and ai_extract.available() and (settings.ai_mode or "auto").lower() != "never":
            import fitz
            total = len(fitz.open(path))
            skip_ocr = total > 0 and len(scanned_pdf_pages(path)) >= total / 2  # mesma regra do pipeline
        text = extract_text(path, path.suffix, ocr=not skip_ocr)
        text = text.replace("\x00", "")  # o PostgreSQL recusa o caractere nulo
        record.extracted_text = text
        record.status = ImportStatus.extracted if text.strip() else ImportStatus.needs_review
    except Exception as exc:
        record.extracted_text, record.status = f"[Falha na extração: {exc}]", ImportStatus.failed


def _key_from(record: SourceFile) -> dict[int, str]:
    key = answer_key.extract_key(record.extracted_text or "")
    if len(key) < 3 and ai_extract.available() and (record.extracted_text or "").strip():
        try:
            key = ai_extract.extract_answer_key(record.extracted_text) or key
        except Exception:
            pass
    return key


def link_answer_file(db: Session, record: SourceFile) -> dict:
    """Arquivo "X_gabarito": guarda e aplica nas questões de "X" (se já estiver no acervo)."""
    base = answer_key.key_base(record.original_name)
    key = _key_from(record)
    record.status = ImportStatus.completed if key else ImportStatus.needs_review
    targets = [f for f in db.query(SourceFile).filter_by(owner_id=OWNER).all()
               if f.id != record.id and answer_key.key_base(f.original_name) is None
               and answer_key.base_name(f.original_name) == base]
    applied, names = 0, []
    for f in targets:
        qs = db.query(Question).filter_by(source_file_id=f.id).all()
        applied += answer_key.apply_key(qs, key)
        saneamento.revalidar(qs)
        names.append(f.original_name)
    db.commit()
    if not key:
        msg = "Não consegui ler respostas neste arquivo de gabarito."
    elif names:
        msg = f"Gabarito com {len(key)} respostas aplicado em {applied} questões de {', '.join(names)}."
    else:
        msg = (f"Gabarito com {len(key)} respostas guardado. Ele será aplicado sozinho quando você enviar "
               f"o arquivo de questões com o mesmo nome (sem “_gabarito”).")
    return {"questions": [], "found": 0, "with_answer": 0, "with_explanation": 0, "message": msg, "key_size": len(key)}


def apply_pending_key(db: Session, record: SourceFile) -> int:
    """Arquivo de questões: se o "_gabarito" dele já está no acervo, aplica agora."""
    base = answer_key.base_name(record.original_name)
    for f in db.query(SourceFile).filter_by(owner_id=OWNER).all():
        if f.id != record.id and answer_key.key_base(f.original_name) == base:
            key = _key_from(f)
            qs = db.query(Question).filter_by(source_file_id=record.id).all()
            n = answer_key.apply_key(qs, key)
            saneamento.revalidar(qs)
            db.commit()
            return n
    return 0


def build_questions(db: Session, record: SourceFile) -> dict:
    """(Re)cria as questões de um arquivo: só questões + gabarito, já padronizadas."""
    if answer_key.key_base(record.original_name):
        return link_answer_file(db, record)
    path = Path(record.stored_path)
    parsed, method, warning = extract_questions(record.extracted_text or "", path if path.exists() else None, path.suffix)
    old_ids = [i for (i,) in db.query(Question.id).filter_by(source_file_id=record.id).all()]
    if old_ids and not parsed["found"]:
        # não apaga o que já existia se a nova leitura não encontrou nada
        db.commit()
        return {**parsed, "found": 0, "method": method, "warning": warning or "Mantive as questões que já existiam."}
    # respostas já dadas nas questões antigas deste arquivo: guardadas pela chave do enunciado
    old_attempts: dict[str, list[int]] = {}
    if old_ids:
        for oq in db.query(Question).filter(Question.id.in_(old_ids)).all():
            k = curadoria.chave(oq.statement, curadoria.opcoes_de(oq))
            old_attempts.setdefault(k, []).extend(a for (a,) in db.query(Attempt.id).filter_by(question_id=oq.id).all())
    # chaves que já existem no acervo (outros arquivos) para não duplicar
    existentes = {curadoria.chave(x.statement, curadoria.opcoes_de(x)): x.id for x in
                  db.query(Question).filter(Question.owner_id == OWNER, ~Question.id.in_(old_ids or [0])).all()}
    novas: list[tuple[str, Question]] = []
    duplicadas = problemas = 0
    for q in parsed["questions"]:
        saneamento.curar(q, record.extracted_text or "")
        k = curadoria.chave(q["statement"], q["options"])
        if k in existentes or any(k == kk for kk, _ in novas):
            duplicadas += 1
            continue
        o = q["options"]
        problemas += 1 if q["problems"] else 0
        nq = Question(owner_id=OWNER, source_file_id=record.id, source_question_number=str(q["number"]),
            subject=q["subject"], topic=q["topic"], statement=q["statement"],
            option_a=o["A"], option_b=o["B"], option_c=o["C"], option_d=o["D"], option_e=o["E"],
            correct_option=q["correct"], explanation=q["explanation"], legal_basis=q["legal_basis"],
            answer_verified=bool(q["correct"]), needs_review=bool(q["problems"]),
            review_reasons=saneamento.motivos(q), original_subject=q["original_subject"][:160])
        db.add(nq)
        novas.append((k, nq))
    db.flush()
    if old_ids:
        # o histórico de respostas passa para a questão nova equivalente; o que não tiver par é apagado
        for k, nq in novas:
            if old_attempts.get(k):
                db.query(Attempt).filter(Attempt.id.in_(old_attempts[k])).update({Attempt.question_id: nq.id}, synchronize_session=False)
        db.query(Attempt).filter(Attempt.question_id.in_(old_ids)).delete(synchronize_session=False)
        db.query(Question).filter(Question.id.in_(old_ids)).delete(synchronize_session=False)
    validas = len(novas) - problemas
    pendentes = sum(1 for _, x in novas if not x.correct_option
                    and "alternativas faltando" not in (x.review_reasons or "")
                    and "enunciado" not in (x.review_reasons or ""))
    parsed = {**parsed, "found": validas, "read": len(parsed["questions"]),
              "new": len(novas), "pending_answer": pendentes,
              "with_answer": sum(1 for _, x in novas if x.correct_option and not x.needs_review),
              "duplicates": duplicadas, "problems": problemas}
    record.status = ImportStatus.completed if validas else ImportStatus.needs_review
    db.commit()
    from_key = apply_pending_key(db, record) if novas else 0
    if from_key:
        # gabarito separado pode liberar questões que estavam aguardando
        qs = db.query(Question).filter_by(source_file_id=record.id).all()
        parsed = {**parsed,
                  "found": sum(1 for x in qs if not x.needs_review),
                  "pending_answer": sum(1 for x in qs if not x.correct_option
                                        and "alternativas faltando" not in (x.review_reasons or "")
                                        and "enunciado" not in (x.review_reasons or "")),
                  "problems": sum(1 for x in qs if x.needs_review),
                  "with_answer": sum(1 for x in qs if x.correct_option and not x.needs_review)}
        warning = (warning + " " if warning else "") + f"Gabarito do arquivo separado aplicado em {from_key} questões."
    return {**parsed, "method": method, "warning": warning}

def summary_message(parsed: dict, text: str = "") -> str:
    if parsed.get("message"):
        return parsed["message"]
    warn = (" " + parsed["warning"]) if parsed.get("warning") else ""
    read = parsed.get("read", parsed["found"])
    if not read:
        if not (text or "").strip() or text.startswith("["):
            base = "Não consegui ler texto neste arquivo (pode ser uma foto/scan muito escura ou protegida)."
        else:
            base = ("Li o arquivo, mas não encontrei questões (enunciado + alternativas, com ou sem "
                    "letras A–E, ou itens Certo/Errado).")
        if not ai_extract.available():
            base += (" A leitura por IA está desligada: para ativá-la, crie uma chave gratuita no "
                     "Google AI Studio e cadastre a variável GEMINI_API_KEY no Render (Environment). "
                     "Nunca cole a chave aqui no site.")
        return base + warn
    partes = [f"Li {read} questões neste arquivo (pelo {parsed.get('method', 'leitor automático')})"]
    partes.append(f"{parsed['found']} novas entraram prontas para resolver")
    if parsed.get("pending_answer"):
        partes.append(f"{parsed['pending_answer']} aguardando gabarito na Curadoria (Meu acervo) — "
                      f"o gabarito não estava no arquivo e eu não invento resposta")
    outros = (parsed.get("problems") or 0) - (parsed.get("pending_answer") or 0)
    if outros > 0:
        partes.append(f"{outros} com problema de enunciado/alternativas, na Curadoria")
    if parsed.get("duplicates"):
        partes.append(f"{parsed['duplicates']} repetidas ignoradas (já estavam no acervo)")
    return ": ".join([partes[0], "; ".join(partes[1:])]) + "." + warn


def _import_out(record: SourceFile, parsed: dict, prefix: str = "") -> ImportOut:
    return ImportOut(
        id=record.id, original_name=record.original_name, status=record.status.value,
        extracted_characters=len(record.extracted_text or ""),
        message=prefix + summary_message(parsed, record.extracted_text),
        questions_created=parsed.get("found", 0), questions_read=parsed.get("read", parsed.get("found", 0)),
        questions_new=parsed.get("new", parsed.get("found", 0)),
        duplicates_ignored=parsed.get("duplicates", 0), pending_answer=parsed.get("pending_answer", 0),
        with_problems=parsed.get("problems", 0), method=parsed.get("method", ""),
        ai_available=ai_extract.available())

def _backfill_hashes(db: Session) -> None:
    """Registros antigos sem SHA-256 válido: calcula do arquivo guardado, se ele
    ainda existir no disco. Sem arquivo no disco, o registro fica como está
    (a recusa por duplicado vale para tudo que tem hash, inclusive os novos)."""
    pendentes = [f for f in db.query(SourceFile).filter_by(owner_id=OWNER).all()
                 if not f.sha256 or len(f.sha256) != 64]
    mudou = False
    for f in pendentes:
        p = Path(f.stored_path or "")
        if p.is_file():
            f.sha256 = hashlib.sha256(p.read_bytes()).hexdigest()
            mudou = True
    if mudou:
        db.commit()


@app.post("/imports", response_model=ImportOut)
async def import_file(file: UploadFile = File(...), db: Session = Depends(get_db)):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(415, "Formato não suportado. Envie PDF, Word (DOCX/DOC), ODT, RTF, TXT, HTML ou foto (JPG, PNG, HEIC…).")
    content = await file.read()
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"Arquivo excede {settings.max_upload_mb} MB.")
    digest = hashlib.sha256(content).hexdigest()
    safe_name = f"{digest}{suffix}"
    target = Path(settings.upload_dir) / safe_name
    _backfill_hashes(db)
    existing = db.query(SourceFile).filter_by(sha256=digest, owner_id=OWNER).first()
    if existing:
        have = db.query(func.count(Question.id)).filter_by(source_file_id=existing.id).scalar() or 0
        ja_entrou = have > 0 or (answer_key.key_base(existing.original_name)
                                 and existing.status == ImportStatus.completed)
        if ja_entrou:
            # Mesmo conteúdo já importado com sucesso: recusa sem reprocessar,
            # independente do nome com que o arquivo foi enviado desta vez.
            tipo = "PDF" if suffix == ".pdf" else "arquivo"
            detalhe = (f"Ele foi enviado antes como “{existing.original_name}” e trouxe "
                       f"{have} {'questão' if have == 1 else 'questões'}; nada foi duplicado."
                       if have else
                       f"Ele foi enviado antes como “{existing.original_name}” e o gabarito já foi aplicado; nada foi duplicado.")
            return ImportOut(id=existing.id, original_name=existing.original_name,
                             status=existing.status.value,
                             extracted_characters=len(existing.extracted_text or ""),
                             message=f"Este {tipo} já consta na base de questões. {detalhe}",
                             questions_created=0, questions_read=have, questions_new=0,
                             duplicates_ignored=have, ai_available=ai_extract.available(),
                             duplicado=True, questoes_existentes=have)
        # Importação anterior não trouxe questão nenhuma: pode reenviar/reprocessar.
        target.write_bytes(content)
        existing.stored_path = str(target)
        await run_in_threadpool(_extract, existing)  # antes travava o servidor inteiro durante a leitura
        db.commit()
        parsed = await run_in_threadpool(build_questions, db, existing)
        return _import_out(existing, parsed, prefix="Este arquivo já tinha sido enviado, mas não tinha entrado no acervo; ele foi lido de novo. ")
    target.write_bytes(content)
    record = SourceFile(owner_id=OWNER, original_name=file.filename or safe_name, stored_path=str(target), mime_type=file.content_type or "application/octet-stream", sha256=digest, extracted_text="", status=ImportStatus.uploaded)
    await run_in_threadpool(_extract, record)
    db.add(record); db.commit(); db.refresh(record)
    parsed = await run_in_threadpool(build_questions, db, record)
    return _import_out(record, parsed)

@app.get("/imports/status")
def imports_status():
    """A tela Importar usa isto para dizer, em linguagem simples, se a leitura por IA está ligada."""
    provider = ai_extract.provider()
    return {
        "ai_available": bool(provider),
        "ai_provider": {"gemini": "Gemini (Google)", "anthropic": "Claude (Anthropic)"}.get(provider, ""),
        "ai_mode": (settings.ai_mode or "auto").lower(),
        "message": ("Leitura por IA ligada (" + provider + "): ela entra quando o leitor automático não dá conta do layout."
                    if provider else
                    "Leitura por IA desligada. O leitor automático já lê a maioria dos arquivos; "
                    "para a IA ajudar nos layouts difíceis e fotos, crie uma chave gratuita no Google AI Studio "
                    "e cadastre a variável GEMINI_API_KEY no Render (aba Environment do backend), depois faça redeploy. "
                    "Nunca cole a chave aqui no site nem no chat."),
    }


@app.get("/imports", response_model=list[SourceOut])
def list_imports(db: Session = Depends(get_db)):
    counts = dict(db.query(Question.source_file_id, func.count(Question.id)).filter(Question.owner_id == OWNER, Question.needs_review.isnot(True)).group_by(Question.source_file_id).all())
    probs = dict(db.query(Question.source_file_id, func.count(Question.id)).filter(Question.owner_id == OWNER, Question.needs_review.is_(True)).group_by(Question.source_file_id).all())
    no_ans = dict(db.query(Question.source_file_id, func.count(Question.id)).filter(Question.owner_id == OWNER, Question.correct_option.is_(None)).group_by(Question.source_file_id).all())
    files = db.query(SourceFile).filter_by(owner_id=OWNER).order_by(SourceFile.id.desc()).all()
    return [SourceOut(id=f.id, original_name=f.original_name, status=f.status.value, extracted_characters=len(f.extracted_text or ""), questions=counts.get(f.id, 0), without_answer=no_ans.get(f.id, 0), with_problems=probs.get(f.id, 0), created_at=f.created_at.isoformat()) for f in files]


def _delete_questions(db: Session, ids: list[int]) -> int:
    """Apaga questões e as respostas registradas nelas (para o desempenho não ficar com 'fantasmas')."""
    if not ids:
        return 0
    db.query(Attempt).filter(Attempt.question_id.in_(ids)).delete(synchronize_session=False)
    db.query(Question).filter(Question.id.in_(ids)).delete(synchronize_session=False)
    return len(ids)


@app.delete("/imports/{file_id}")
def delete_import(file_id: int, db: Session = Depends(get_db)):
    """Exclui o arquivo do acervo junto com todas as questões dele."""
    f = db.query(SourceFile).filter_by(id=file_id, owner_id=OWNER).first()
    if not f:
        raise HTTPException(404, "Arquivo não encontrado.")
    ids = [i for (i,) in db.query(Question.id).filter_by(source_file_id=f.id).all()]
    n = _delete_questions(db, ids)
    try:
        Path(f.stored_path).unlink(missing_ok=True)
    except Exception:
        pass
    name = f.original_name
    db.delete(f)
    db.commit()
    return {"deleted_questions": n, "message": f"“{name}” excluído do acervo ({n} questões removidas)."}


@app.delete("/imports/{file_id}/sem-gabarito")
def delete_unanswered(file_id: int, db: Session = Depends(get_db)):
    """Mantém o arquivo e apaga só as questões dele que vieram sem gabarito."""
    f = db.query(SourceFile).filter_by(id=file_id, owner_id=OWNER).first()
    if not f:
        raise HTTPException(404, "Arquivo não encontrado.")
    ids = [i for (i,) in db.query(Question.id).filter(Question.source_file_id == f.id, Question.correct_option.is_(None)).all()]
    n = _delete_questions(db, ids)
    left = db.query(func.count(Question.id)).filter_by(source_file_id=f.id).scalar() or 0
    if left == 0:
        f.status = ImportStatus.needs_review
    db.commit()
    return {"deleted_questions": n, "message": f"{n} questões sem gabarito removidas de “{f.original_name}” ({left} continuam no acervo)."}

@app.post("/imports/{file_id}/parse", response_model=ImportOut)
def reparse(file_id: int, db: Session = Depends(get_db)):
    f = db.query(SourceFile).filter_by(id=file_id, owner_id=OWNER).first()
    if not f:
        raise HTTPException(404, "Arquivo não encontrado.")
    _extract(f)  # usa o leitor de texto mais novo, se o arquivo ainda estiver no servidor
    parsed = build_questions(db, f)  # num "_gabarito", reaplica o gabarito
    return _import_out(f, parsed)

@app.get("/imports/{file_id}/preview")
def preview(file_id: int, start: int = 0, chars: int = 3000, db: Session = Depends(get_db)):
    f = db.query(SourceFile).filter_by(id=file_id, owner_id=OWNER).first()
    if not f:
        raise HTTPException(404, "Arquivo não encontrado.")
    return {"total_characters": len(f.extracted_text or ""), "text": (f.extracted_text or "")[start:start + min(chars, 20000)]}

def aluno_id(aluno: str = Query("", max_length=64)) -> str:
    """Progresso é por aparelho: o site gera um id aleatório no navegador e manda em ?aluno=.
    Sem id válido, o progresso não é misturado com o de ninguém."""
    import re as _re
    if not _re.fullmatch(r"[A-Za-z0-9_-]{8,64}", aluno or ""):
        raise HTTPException(400, "Identificador do aluno ausente. Recarregue a página.")
    return "aluno:" + aluno


@app.get("/attempts/resumo")
def resumo_tentativas(aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    """Ids respondidos e ids cuja última tentativa foi erro (modos só-erros / só-não-respondidas)."""
    rows = (db.query(Attempt.question_id, Attempt.is_correct)
            .filter(Attempt.owner_id == aluno, Attempt.is_correct.isnot(None))
            .order_by(Attempt.id.asc()).all())
    last: dict[int, bool] = {}
    for qid, ok in rows:
        last[qid] = bool(ok)
    return {"answered_ids": sorted(last), "error_ids": sorted(q for q, ok in last.items() if not ok)}


@app.delete("/attempts")
def limpar_progresso(aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    n = db.query(Attempt).filter(Attempt.owner_id == aluno).delete(synchronize_session=False)
    db.commit()
    return {"removidas": n}


@app.get("/stats", response_model=StatsOut)
def stats(aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    total_q = db.query(func.count(Question.id)).filter(Question.owner_id == OWNER, Question.needs_review.isnot(True)).scalar() or 0
    # só conta tentativas corrigíveis (is_correct não nulo)
    rows = (db.query(Question.subject, func.count(Attempt.id), func.sum(cast(Attempt.is_correct, Integer)))
            .join(Attempt, Attempt.question_id == Question.id)
            .filter(Attempt.owner_id == aluno, Attempt.is_correct.isnot(None), Question.needs_review.isnot(True))
            .group_by(Question.subject).all())
    by = [SubjectStat(subject=r[0], total=r[1], correct=int(r[2] or 0), wrong=r[1] - int(r[2] or 0)) for r in rows]
    avg = (db.query(func.avg(Attempt.elapsed_seconds)).join(Question, Question.id == Attempt.question_id)
           .filter(Attempt.owner_id == aluno, Question.needs_review.isnot(True)).scalar() or 0)
    attempts = sum(b.total for b in by); correct = sum(b.correct for b in by)
    return StatsOut(total_questions=total_q, attempts=attempts, correct=correct, wrong=attempts - correct, avg_seconds=int(avg), by_subject=by)

def level_for(rate: int) -> str:
    # Vermelho: estudar mais · Amarelo: estudar um pouco menos · Verde: só revisar
    return "red" if rate >= 50 else "yellow" if rate >= 25 else "green"

@app.get("/errors", response_model=ErrorsOut)
def errors(aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    rows = (db.query(Attempt.question_id, Attempt.is_correct, Attempt.id, Question.subject, Question.topic, Question.statement, Question.source_question_number)
            .join(Question, Question.id == Attempt.question_id)
            .filter(Attempt.owner_id == aluno, Attempt.is_correct.isnot(None), Question.needs_review.isnot(True))
            .order_by(Attempt.id.asc()).all())
    topics: dict[tuple, list[int]] = {}
    qs: dict[int, dict] = {}
    for qid, ok, _aid, subject, topic, statement, num in rows:
        t = topics.setdefault((subject, topic), [0, 0]); t[0] += 1; t[1] += 0 if ok else 1
        d = qs.setdefault(qid, dict(id=qid, subject=subject, topic=topic, statement=statement, source_question_number=num, wrong_count=0, attempts=0, last_correct=False))
        d["attempts"] += 1; d["wrong_count"] += 0 if ok else 1; d["last_correct"] = bool(ok)
    topic_out = [TopicError(subject=k[0], topic=k[1], attempts=v[0], errors=v[1], error_rate=round(v[1] / v[0] * 100), level=level_for(round(v[1] / v[0] * 100))) for k, v in topics.items()]
    topic_out.sort(key=lambda t: (-t.error_rate, -t.errors))
    books: dict[str, list[ErrorQuestion]] = {}
    for d in qs.values():
        if d["wrong_count"] > 0:
            books.setdefault(d["subject"], []).append(ErrorQuestion(**{k: v for k, v in d.items() if k != "subject"}))
    notebooks = []
    for subject, items in books.items():
        items.sort(key=lambda e: (e.last_correct, -e.wrong_count, e.id))  # ainda erradas primeiro
        notebooks.append(Notebook(subject=subject, total_questions=len(items), open_questions=sum(1 for e in items if not e.last_correct), questions=items))
    notebooks.sort(key=lambda n: -n.open_questions)
    return ErrorsOut(topics=topic_out, notebooks=notebooks)

@app.get("/questions", response_model=list[QuestionOut])
def list_questions(db: Session = Depends(get_db)):
    return db.query(Question).filter(Question.owner_id == OWNER, Question.needs_review.isnot(True)).order_by(Question.id.asc()).all()


# ------------------------------------------------------------ curadoria do acervo
@app.post("/acervo/saneamento")
def acervo_saneamento(aplicar: bool = False, db: Session = Depends(get_db)):
    """aplicar=false: só simula e devolve o relatório. aplicar=true: grava.
    Limpa cabeçalho/rodapé, converte disciplinas para o edital, separa questões
    com problema e remove duplicatas (o histórico de respostas vai para a cópia que fica)."""
    return saneamento.sanear(db, OWNER, aplicar)


@app.get("/acervo/problemas")
def acervo_problemas(db: Session = Depends(get_db)):
    qs = db.query(Question).filter(Question.owner_id == OWNER, Question.needs_review.is_(True)).order_by(Question.id).all()
    nomes = {f.id: f.original_name for f in db.query(SourceFile).filter_by(owner_id=OWNER).all()}
    return [dict(id=q.id, source_file_id=q.source_file_id, arquivo=nomes.get(q.source_file_id, ""),
                 numero=q.source_question_number, disciplina=q.subject,
                 motivos=q.review_reasons, enunciado=q.statement, alternativas=curadoria.opcoes_de(q),
                 gabarito=q.correct_option, sem_gabarito=not q.correct_option,
                 comentario=q.explanation) for q in qs]


@app.post("/acervo/problemas/{question_id}/gabarito")
def marcar_gabarito(question_id: int, data: GabaritoIn, db: Session = Depends(get_db)):
    """Curadoria com 1 clique: o John marca a alternativa correta de uma questão
    que veio sem gabarito. Se era só isso que faltava, ela entra no acervo na hora."""
    letra = (data.letra or "").strip().upper()
    if letra not in tuple("ABCDE"):
        raise HTTPException(400, "Letra inválida: use A, B, C, D ou E.")
    q = db.query(Question).filter_by(id=question_id, owner_id=OWNER).first()
    if not q:
        raise HTTPException(404, "Questão não encontrada.")
    if not (curadoria.opcoes_de(q).get(letra) or "").strip():
        raise HTTPException(400, f"A alternativa {letra} está vazia nesta questão.")
    q.correct_option = letra
    q.answer_verified = True
    saneamento.revalidar([q])
    db.commit()
    return {"ok": True, "id": q.id, "gabarito": letra, "needs_review": bool(q.needs_review),
            "motivos": q.review_reasons,
            "message": (f"Gabarito {letra} gravado. A questão entrou no acervo e já pode ser resolvida."
                        if not q.needs_review else
                        f"Gabarito {letra} gravado, mas a questão continua na Curadoria: {q.review_reasons}")}


@app.get("/disciplinas")
def disciplinas(db: Session = Depends(get_db)):
    """Disciplinas do edital na ordem oficial, inclusive as que ainda não têm questões."""
    cont = dict(db.query(Question.subject, func.count(Question.id)).filter(
        Question.owner_id == OWNER, Question.needs_review.isnot(True)).group_by(Question.subject).all())
    return [dict(disciplina=d, questoes=cont.get(d, 0), grupo_vulneravel=d in curadoria.GRUPOS_VULNERAVEIS,
                 bloco="Conhecimentos Gerais" if i < 3 else "Conhecimentos Específicos" if i < 13 else "")
            for i, d in enumerate(curadoria.TODAS)]

@app.post("/attempts")
def save_attempt(data: AttemptIn, aluno: str = Depends(aluno_id), db: Session = Depends(get_db)):
    q = db.query(Question).filter_by(id=data.question_id, owner_id="local-dev").first()
    if not q:
        raise HTTPException(404, "Questão não encontrada.")
    correct = None if not q.correct_option else (data.selected_option == q.correct_option and not data.timed_out)
    attempt = Attempt(owner_id=aluno, question_id=q.id, selected_option=data.selected_option, is_correct=correct, elapsed_seconds=max(0, data.elapsed_seconds), timed_out=data.timed_out)
    db.add(attempt); db.commit(); db.refresh(attempt)
    return {"id": attempt.id, "is_correct": correct, "answer_verified": q.answer_verified, "correct_option": q.correct_option if q.answer_verified else None}


# ---------------- Lei seca ----------------
STALE_DAYS = 7

def _legal_row(db: Session, key: str):
    return db.query(LegalText).filter_by(owner_id=OWNER, key=key).first()

def _refresh_legal(db: Session, entry: dict, url: str | None = None) -> LegalText:
    row = _legal_row(db, entry["key"])
    target = url or (row.url if row and row.url else entry["url"])
    if not target:
        raise HTTPException(400, "Esta norma não tem endereço oficial cadastrado. Informe o link ou cole o texto.")
    try:
        text = lei_seca.fetch_law_text(target)
    except Exception as exc:
        if row:
            row.last_error = str(exc)[:500]; db.commit()
        raise HTTPException(502, f"Não consegui baixar o texto oficial agora: {exc}")
    if not row:
        row = LegalText(owner_id=OWNER, key=entry["key"]); db.add(row)
    row.url, row.content, row.fetched_at, row.last_error = target, text, datetime.utcnow(), ""
    db.commit(); db.refresh(row)
    return row

@app.get("/lei-seca")
def legal_catalog(db: Session = Depends(get_db)):
    rows = {r.key: r for r in db.query(LegalText).filter_by(owner_id=OWNER).all()}
    out = []
    for g in lei_seca.CATALOG:
        out.append({"group": g["group"], "subject": g["subject"], "topics": [
            {**t, "url": (rows[t["key"]].url if t["key"] in rows and rows[t["key"]].url else t["url"]),
             "downloaded": t["key"] in rows and bool(rows[t["key"]].content),
             "fetched_at": rows[t["key"]].fetched_at.isoformat() if t["key"] in rows else None}
            for t in g["topics"]]})
    return out

@app.get("/lei-seca/{key}")
def legal_text(key: str, db: Session = Depends(get_db)):
    entry = lei_seca.find_entry(key)
    if not entry:
        raise HTTPException(404, "Norma não encontrada no catálogo.")
    row = _legal_row(db, key)
    warning = ""
    stale = row is None or not row.content or (row.url and row.fetched_at < datetime.utcnow() - timedelta(days=STALE_DAYS))
    if stale and (entry["url"] or (row and row.url)):
        try:
            row = _refresh_legal(db, entry)
        except HTTPException as exc:
            if not row or not row.content:
                raise
            warning = f"Mostrando a cópia guardada ({exc.detail})"
    if not row or not row.content:
        raise HTTPException(404, "Ainda não há texto desta norma. Informe o link oficial ou cole o texto.")
    return {"key": key, "title": entry["title"], "url": row.url, "fetched_at": row.fetched_at.isoformat(), "text": row.content, "warning": warning}

@app.post("/lei-seca/{key}/refresh")
def legal_refresh(key: str, db: Session = Depends(get_db)):
    entry = lei_seca.find_entry(key)
    if not entry:
        raise HTTPException(404, "Norma não encontrada no catálogo.")
    row = _refresh_legal(db, entry)
    return {"key": key, "title": entry["title"], "url": row.url, "fetched_at": row.fetched_at.isoformat(), "text": row.content, "warning": ""}

@app.put("/lei-seca/{key}")
def legal_set_source(key: str, data: LegalSource, db: Session = Depends(get_db)):
    entry = lei_seca.find_entry(key)
    if not entry:
        raise HTTPException(404, "Norma não encontrada no catálogo.")
    if data.content and data.content.strip():
        row = _legal_row(db, key)
        if not row:
            row = LegalText(owner_id=OWNER, key=key); db.add(row)
        row.content, row.fetched_at, row.last_error = data.content.strip(), datetime.utcnow(), ""
        if data.url: row.url = data.url
        db.commit(); db.refresh(row)
    elif data.url:
        if not lei_seca.host_ok(data.url):
            raise HTTPException(400, "Use um link https de site oficial (planalto.gov.br, al.pb.gov.br…).")
        row = _refresh_legal(db, entry, data.url)
    else:
        raise HTTPException(400, "Envie url ou content.")
    return {"key": key, "title": entry["title"], "url": row.url, "fetched_at": row.fetched_at.isoformat(), "text": row.content, "warning": ""}
