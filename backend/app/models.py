import enum
from datetime import datetime
from sqlalchemy import String, Text, Integer, Boolean, DateTime, ForeignKey, Enum, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .database import Base

class ImportStatus(str, enum.Enum):
    uploaded = "uploaded"
    extracted = "extracted"
    needs_review = "needs_review"
    completed = "completed"
    failed = "failed"

class SourceFile(Base):
    __tablename__ = "source_files"
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(120), index=True, default="local-dev")
    original_name: Mapped[str] = mapped_column(String(255))
    stored_path: Mapped[str] = mapped_column(String(500))
    mime_type: Mapped[str] = mapped_column(String(120))
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    extracted_text: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[ImportStatus] = mapped_column(Enum(ImportStatus), default=ImportStatus.uploaded)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class Question(Base):
    __tablename__ = "questions"
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(120), index=True, default="local-dev")
    source_file_id: Mapped[int | None] = mapped_column(ForeignKey("source_files.id"), nullable=True)
    source_question_number: Mapped[str | None] = mapped_column(String(40), nullable=True)
    subject: Mapped[str] = mapped_column(String(120), default="Não classificada")
    topic: Mapped[str] = mapped_column(String(160), default="Não classificado")
    exam_board: Mapped[str] = mapped_column(String(80), default="FCC")
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    statement: Mapped[str] = mapped_column(Text)
    option_a: Mapped[str] = mapped_column(Text, default="")
    option_b: Mapped[str] = mapped_column(Text, default="")
    option_c: Mapped[str] = mapped_column(Text, default="")
    option_d: Mapped[str] = mapped_column(Text, default="")
    option_e: Mapped[str] = mapped_column(Text, default="")
    correct_option: Mapped[str | None] = mapped_column(String(1), nullable=True)
    explanation: Mapped[str] = mapped_column(Text, default="")
    legal_basis: Mapped[str] = mapped_column(Text, default="")
    answer_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    # Curadoria: questões com problema ficam fora do acervo do aluno até serem corrigidas
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False)
    review_reasons: Mapped[str] = mapped_column(Text, default="")
    original_subject: Mapped[str] = mapped_column(String(160), default="")  # rótulo antigo, antes do edital
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class Attempt(Base):
    __tablename__ = "attempts"
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(120), index=True, default="local-dev")
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id"))
    selected_option: Mapped[str | None] = mapped_column(String(1), nullable=True)
    is_correct: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    elapsed_seconds: Mapped[int] = mapped_column(Integer, default=0)
    timed_out: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class LegalText(Base):
    """Texto de lei seca guardado (baixado da fonte oficial ou colado pelo usuário)."""
    __tablename__ = "legal_texts"
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(120), index=True, default="local-dev")
    key: Mapped[str] = mapped_column(String(80), index=True)
    url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    content: Mapped[str] = mapped_column(Text, default="")
    fetched_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    last_error: Mapped[str] = mapped_column(Text, default="")
