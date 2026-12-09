from pydantic import BaseModel, ConfigDict
from typing import Optional

class QuestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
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
    questions_created: int = 0

class SourceOut(BaseModel):
    id: int
    original_name: str
    status: str
    extracted_characters: int
    questions: int
    created_at: str

class SubjectStat(BaseModel):
    subject: str
    total: int
    correct: int

class StatsOut(BaseModel):
    total_questions: int
    attempts: int
    correct: int
    avg_seconds: int
    by_subject: list[SubjectStat]
