import enum
from datetime import datetime
from sqlalchemy import String, Text, Integer, Boolean, DateTime, ForeignKey, Enum, UniqueConstraint, LargeBinary
from sqlalchemy.orm import Mapped, mapped_column, relationship, deferred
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

class User(Base):
    """Conta do aluno: o progresso (attempts.owner_id = 'user:<id>') acompanha
    a conta em qualquer dispositivo. Senha só como hash com salt."""
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)  # normalizado (minúsculas)
    name: Mapped[str] = mapped_column(String(80), default="")
    password_hash: Mapped[str] = mapped_column(String(255))
    tema: Mapped[str] = mapped_column(String(20), default="automatico")  # claro | escuro | automatico
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class AuthSession(Base):
    """Sessão de login: guarda só o SHA-256 do token (o token em si fica no aparelho)."""
    __tablename__ = "auth_sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class LocalClaim(Base):
    """Vínculo do progresso de um aparelho (id local) a uma conta.
    Impede que outra conta reivindique o mesmo progresso local."""
    __tablename__ = "local_claims"
    id: Mapped[int] = mapped_column(primary_key=True)
    local_id: Mapped[str] = mapped_column(String(80), unique=True, index=True)  # 'aluno:<id>'
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class MapaMental(Base):
    """Mapa mental do aluno (imagem ou PDF) guardado NO BANCO, em bytes:
    o disco do Render é efêmero, então arquivo em disco sumiria no redeploy.
    Dono no mesmo padrão do progresso: 'user:<id>' logado (qualquer
    dispositivo) ou 'aluno:<id>' visitante (só neste aparelho)."""
    __tablename__ = "mapas_mentais"
    __table_args__ = (UniqueConstraint("owner_id", "sha256", name="uq_mapa_owner_sha"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(120), index=True)
    titulo: Mapped[str] = mapped_column(String(160), default="")
    disciplina: Mapped[str] = mapped_column(String(120), default="")
    nome_original: Mapped[str] = mapped_column(String(255), default="")
    content_type: Mapped[str] = mapped_column(String(80), default="application/octet-stream")
    tamanho: Mapped[int] = mapped_column(Integer, default=0)
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    # deferred: a listagem não carrega os bytes, só o download/visualização
    dados: Mapped[bytes] = deferred(mapped_column(LargeBinary))
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
