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
    # Metadados de prova para o selo "banca · ano · órgão · nível";
    # banca vazia = não informada, nunca presumir FCC.
    exam_board: str = ""
    year: Optional[int] = None
    orgao: str = ""
    cargo: str = ""
    nivel: str = ""  # medio | superior | ""
    fonte: str = ""  # oficial_fcc | inedita | material_john | ""

class AttemptIn(BaseModel):
    question_id: int
    selected_option: Optional[str] = None
    elapsed_seconds: int = 0
    timed_out: bool = False
    # Modo offline: id gerado no aparelho (idempotência) e o instante em
    # que a resposta foi dada sem internet.
    client_id: Optional[str] = None
    respondido_em: Optional[str] = None

class SincronizarIn(BaseModel):
    respostas: list[AttemptIn] = []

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
    # Metadados de prova aplicados nesta importação (eco para a tela confirmar)
    banca: str = ""
    ano: Optional[int] = None
    orgao: str = ""
    cargo: str = ""
    nivel: str = ""
    fonte: str = ""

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
    banca: str = ""
    ano: Optional[int] = None
    orgao: str = ""
    cargo: str = ""
    nivel: str = ""
    fonte: str = ""
    prova_oficial: bool = False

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
    # Origem para o selo no quadro de erros (oficial × inédita × material)
    exam_board: str = ""
    year: Optional[int] = None
    orgao: str = ""
    nivel: str = ""
    fonte: str = ""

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

class GerarQuestoesIn(BaseModel):
    articles: str = ""
    quantidade: int = 10
    novo: bool = False  # True = ignorar cache e gerar questões novas
    excluir_ids: list[str] = []  # banco do Spider: não repetir as já vistas

class RegistrarIn(BaseModel):
    email: str = ""
    senha: str = ""
    nome: Optional[str] = None
    aceitou_termos: bool = False
    termos_versao: Optional[str] = None

class EntrarIn(BaseModel):
    email: str = ""
    senha: str = ""

class UsuarioOut(BaseModel):
    id: int
    email: str
    nome: str = ""
    tema: str = "automatico"
    criado_em: Optional[str] = None
    foto: str = ""
    termos_versao: str = ""
    termos_aceitos: bool = False
    concurso: Optional[dict] = None

class AuthOut(BaseModel):
    token: str
    usuario: UsuarioOut
    expira_em: str

class ReivindicarIn(BaseModel):
    aluno: str = ""  # id local do aparelho (sem o prefixo 'aluno:')

class CronogramaIn(BaseModel):
    datas: list[str] = []

class CronometroIn(BaseModel):
    estado: Optional[dict] = None  # None = encerrado (túmulo, não ressuscita)
    atualizadoEm: int = 0

class EstadoItemIn(BaseModel):
    valor: object = None
    atualizadoEm: int = 0

class EstadoIn(BaseModel):
    itens: dict[str, EstadoItemIn] = {}

class PreferenciasIn(BaseModel):
    tema: Optional[str] = None
    nome: Optional[str] = None
    foto: Optional[str] = None  # data URL JPEG/PNG pequena; "" remove
    concurso: Optional[dict] = None  # concurso configurável da conta

class SimuladoIn(BaseModel):
    # Só para teste interno (cronômetro/entrega automática); a tela nunca
    # envia — o padrão é 3h do edital e valores acima disso são cortados.
    duracao_segundos: Optional[int] = None

class SimuladoRespostaIn(BaseModel):
    resposta: Optional[str] = None  # A-E, ou null para desmarcar (voltar ao branco)
    marcada_revisar: Optional[bool] = None

class MapaOut(BaseModel):
    id: int
    titulo: str = ""
    disciplina: str = ""
    nome_original: str = ""
    content_type: str = ""
    tamanho: int = 0
    criado_em: str = ""
    duplicado: bool = False  # mesmo conteúdo já constava no acervo do dono
    message: str = ""

class RecuperarSenhaIn(BaseModel):
    email: str = ""

class RedefinirSenhaIn(BaseModel):
    token: str = ""
    nova_senha: str = ""

class AceitarTermosIn(BaseModel):
    versao: Optional[str] = None

class SessaoEstudoIniciarIn(BaseModel):
    client_id: Optional[str] = None  # id do aparelho: iniciar idempotente
    tipo: str = "cronometro"
    disciplina: str = ""
    topico: str = ""
    meta_segundos: Optional[int] = None
    iniciado_em: Optional[str] = None  # ISO com fuso; sem fuso é ignorado

class SessaoEstudoEncerrarIn(BaseModel):
    pausas_segundos: int = 0
    encerrado_em: Optional[str] = None  # ISO com fuso; sem fuso é ignorado
    abandonada: bool = False
