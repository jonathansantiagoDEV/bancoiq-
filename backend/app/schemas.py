from pydantic import BaseModel, ConfigDict
from typing import Optional

class QuestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    review_reasons: str | None = ""
    subject: str
    topic: str
    statement: str
    option_a: str
    option_b: str
    option_c: str
    option_d: str
    option_e: str
    correct_option: Optional[str] = None
    explanation: str = ""
    legal_basis: str = ""
    source_question_number: Optional[str] = None
    source_file_id: Optional[int] = None

class AttemptIn(BaseModel):
    question_id: int
    selected_option: Optional[str] = None
    elapsed_seconds: int = 0
    timed_out: bool = False

class ImportOut(BaseModel):
    id: int
    original_name: str
    status: str
    extracted_characters: int
    message: str
    questions_created: int = 0  # novas que entraram prontas para resolver
    questions_read: int = 0  # questões lidas no arquivo
    questions_new: int = 0  # novas gravadas (prontas + aguardando gabarito/problema)
    duplicates_ignored: int = 0
    pending_answer: int = 0  # aguardando gabarito na Curadoria
    with_problems: int = 0
    method: str = ""
    ai_available: bool = False
    duplicado: bool = False  # mesmo conteúdo (SHA-256) já constava na base: envio recusado
    questoes_existentes: int = 0  # quantas questões o arquivo já importado trouxe

class GabaritoIn(BaseModel):
    letra: str

class SourceOut(BaseModel):
    id: int
    original_name: str
    status: str
    extracted_characters: int
    questions: int
    with_problems: int = 0
    without_answer: int = 0
    created_at: str

class SubjectStat(BaseModel):
    subject: str
    total: int
    correct: int
    wrong: int = 0

class StatsOut(BaseModel):
    total_questions: int
    attempts: int
    correct: int
    wrong: int = 0
    avg_seconds: int
    by_subject: list[SubjectStat]

class TopicError(BaseModel):
    subject: str
    topic: str
    attempts: int
    errors: int
    error_rate: int
    level: str  # "red" | "yellow" | "green"

class ErrorQuestion(BaseModel):
    id: int
    topic: str
    statement: str
    source_question_number: Optional[str] = None
    wrong_count: int
    attempts: int
    last_correct: bool

class Notebook(BaseModel):
    subject: str
    total_questions: int
    open_questions: int
    questions: list[ErrorQuestion]

class ErrorsOut(BaseModel):
    topics: list[TopicError]
    notebooks: list[Notebook]

class LegalSource(BaseModel):
    url: Optional[str] = None
    content: Optional[str] = None
