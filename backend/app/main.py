from pathlib import Path
import hashlib
from fastapi import FastAPI, UploadFile, File, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from .config import settings
from .database import Base, engine, get_db
from .models import SourceFile, Question, Attempt, ImportStatus
from .schemas import ImportOut, QuestionOut, AttemptIn
from .services.ingestion import extract_text

Base.metadata.create_all(bind=engine)
app = FastAPI(title="DPE-PB Questões API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=[o.strip().rstrip("/") for o in settings.cors_origins.split(",") if o.strip()], allow_origin_regex=settings.cors_origin_regex, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)

@app.get("/health")
def health():
    return {"status": "ok", "service": "dpe-pb-questoes"}

@app.post("/imports", response_model=ImportOut)
async def import_file(file: UploadFile = File(...), db: Session = Depends(get_db)):
    allowed = {".pdf", ".docx", ".doc", ".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff"}
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in allowed:
        raise HTTPException(415, "Formato não suportado.")
    content = await file.read()
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"Arquivo excede {settings.max_upload_mb} MB.")
    digest = hashlib.sha256(content).hexdigest()
    existing = db.query(SourceFile).filter_by(sha256=digest, owner_id="local-dev").first()
    if existing:
        return ImportOut(id=existing.id, original_name=existing.original_name, status=existing.status.value, extracted_characters=len(existing.extracted_text), message="Este arquivo já foi importado; nenhum duplicado foi criado.")
    safe_name = f"{digest}{suffix}"
    target = Path(settings.upload_dir) / safe_name
    target.write_bytes(content)
    try:
        extracted = extract_text(target, suffix)
        status = ImportStatus.extracted if extracted.strip() else ImportStatus.needs_review
    except Exception as exc:
        extracted, status = f"[Falha na extração: {exc}]", ImportStatus.failed
    record = SourceFile(owner_id="local-dev", original_name=file.filename or safe_name, stored_path=str(target), mime_type=file.content_type or "application/octet-stream", sha256=digest, extracted_text=extracted, status=status)
    db.add(record); db.commit(); db.refresh(record)
    return ImportOut(id=record.id, original_name=record.original_name, status=record.status.value, extracted_characters=len(extracted), message="Arquivo preservado e texto extraído. As questões aguardam estruturação e validação antes de entrar no banco definitivo.")

@app.get("/questions", response_model=list[QuestionOut])
def list_questions(db: Session = Depends(get_db)):
    return db.query(Question).filter_by(owner_id="local-dev").order_by(Question.id.asc()).all()

@app.post("/attempts")
def save_attempt(data: AttemptIn, db: Session = Depends(get_db)):
    q = db.query(Question).filter_by(id=data.question_id, owner_id="local-dev").first()
    if not q:
        raise HTTPException(404, "Questão não encontrada.")
    correct = None if not q.correct_option else (data.selected_option == q.correct_option and not data.timed_out)
    attempt = Attempt(owner_id="local-dev", question_id=q.id, selected_option=data.selected_option, is_correct=correct, elapsed_seconds=max(0, data.elapsed_seconds), timed_out=data.timed_out)
    db.add(attempt); db.commit(); db.refresh(attempt)
    return {"id": attempt.id, "is_correct": correct, "answer_verified": q.answer_verified, "correct_option": q.correct_option if q.answer_verified else None}

