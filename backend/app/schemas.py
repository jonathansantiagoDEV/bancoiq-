import math

from pydantic import BaseModel, ConfigDict, Field, field_validator
from typing import Annotated, Optional

def _recusar_surrogate(texto: str, mensagem: str):
    # S-485: surrogate solto (JSON "\\ud800") nao e UTF-8 valido;
    # gravado no estado/cronometro/concurso derrubava o commit e a
    # serializacao da resposta com 500 (classe S-153). Recusa aqui.
    try:
        texto.encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError(mensagem)

def _recusar_se_absurdo(valor, teto: int, mensagem: str):
    # Estimativa iterativa com saida cedo, sem montar a string
    # serializada: cada no custa base + texto das strings/chaves.
    total = 0
    pilha = [valor]
    while pilha:
        no = pilha.pop()
        total += 4
        # S-153: NaN/Infinity nao sao JSON valido; gravados com
        # json.dumps voltavam crus na leitura e o JSON.parse do
        # navegador recusava o corpo inteiro (sync quebrada).
        if isinstance(no, float) and not math.isfinite(no):
            raise ValueError(mensagem)
        if isinstance(no, str):
            total += len(no)
            _recusar_surrogate(no, mensagem)
        elif isinstance(no, dict):
            for chave, item in no.items():
                if isinstance(chave, str):
                    total += len(chave)
                    _recusar_surrogate(chave, mensagem)
                pilha.append(item)
        elif isinstance(no, (list, tuple)):
            pilha.extend(no)
        if total > teto:
            raise ValueError(mensagem)
    return valor

def _recusar_bool(valor):
    # S-215: bool e subclasse de int e o pydantic converte
    # true em 1 nos campos int (question_id=true casava a
    # questao 1; quantidade/duracao/meta/pausas/elapsed=true
    # viravam 1 inventado). Campo de acao recusa bool.
    if isinstance(valor, bool):
        raise ValueError("Valor booleano não é número válido.")
    return valor

def detalhe_validacao_seguro(erros):
    # S-153: o erro de validacao padrao ecoa o input recebido; com
    # NaN/Infinity dentro, serializar esse eco quebra e o 422 vira
    # 500. So loc/msg/type voltam (o front nao usa o eco).
    return [{"loc": list(e.get("loc") or ()),
             "msg": str(e.get("msg") or "Valor inválido."),
             "type": str(e.get("type") or "value_error")}
            for e in erros]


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

    # S-498: linha legada com NULL em campo texto derrubava a
    # listagem inteira (default so vale campo ausente, nao None
    # explicito). NULL degrada p/ vazio na leitura, sem esconder
    # a questao nem apagar dado.
    # S-592: idem nao-texto (BLOB invalido/int, review_reasons
    # fora da lista) e year/source_file_id em texto lixo/NaN —
    # so o NULL era coberto e o resto seguia derrubando a lista
    # (classe S-511/S-583). Texto numerico vale como numero;
    # lixo vale None, sem inventar ano/id.
    @field_validator("review_reasons", "subject", "topic",
                     "statement", "option_a", "option_b", "option_c",
                     "option_d", "option_e", "explanation",
                     "legal_basis", "exam_board", "orgao", "cargo",
                     "nivel", "fonte", mode="before")
    @classmethod
    def _texto_legado_vira_vazio(cls, valor):
        return valor if isinstance(valor, str) else ""

    @field_validator("correct_option", mode="before")
    @classmethod
    def _gabarito_legado(cls, valor):
        return valor if isinstance(valor, str) else None

    @field_validator("source_question_number", mode="before")
    @classmethod
    def _numero_legado(cls, valor):
        if isinstance(valor, str):
            return valor
        if isinstance(valor, int) and not isinstance(valor, bool):
            return str(valor)
        return None

    @field_validator("source_file_id", "year", mode="before")
    @classmethod
    def _inteiro_legado(cls, valor):
        if isinstance(valor, bool) or valor is None:
            return None
        if isinstance(valor, int):
            return valor
        if isinstance(valor, float):
            return int(valor) if math.isfinite(valor) else None
        if isinstance(valor, str):
            texto = valor.strip()
            digitos = texto[1:] if texto[:1] in ("+", "-") else texto
            if digitos.isascii() and digitos.isdigit() \
                    and len(digitos) <= 18:
                return int(texto)
        return None

class AttemptIn(BaseModel):
    # S-134: faixa do id (positivo, dentro do bigint do Postgres);
    # sem ela inteiro gigante ia direto a query e estourava a
    # comparacao (500) em vez da recusa amigavel de questao ausente.
    question_id: int = Field(ge=1, le=9223372036854775807)
    # S-130: tetos generosos (uso real: letra A-E, client_id ate 64
    # pela regex do servico, respondido_em ISO); sem eles texto
    # gigante era ecoado na resposta e usado como chave de ordenacao.
    selected_option: Optional[str] = Field(default=None, max_length=8)
    # S-148: faixa generosa (servico corta em 0..86400); sem ela
    # inteiro absurdo era parseado inteiro antes desse corte.
    elapsed_seconds: int = Field(default=0, ge=-864000, le=864000)
    timed_out: bool = False
    # Modo offline: id gerado no aparelho (idempotência) e o instante em
    # que a resposta foi dada sem internet.
    client_id: Optional[str] = Field(default=None, max_length=64)
    respondido_em: Optional[str] = Field(default=None, max_length=40)

    @field_validator("question_id", "elapsed_seconds", mode="before")
    @classmethod
    def _sem_bool(cls, valor):
        return _recusar_bool(valor)

class SincronizarIn(BaseModel):
    # S-130: 10x o lote legitimo (MAX_RESPOSTAS_LOTE=500 no servico,
    # cujo 413 amigavel segue valendo de 501 a 5000); sem teto a
    # lista gigante era parseada inteira antes dessa recusa.
    respostas: list[AttemptIn] = Field(default=[], max_length=5000)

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
    # S-131: handler so aceita uma letra A-E; teto generoso evita
    # parsear/normalizar texto gigante a cada pedido.
    letra: str = Field(max_length=8)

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

    # S-616: arquivo legado com BLOB/NULL em campo texto e ano em
    # texto lixo/NaN derrubava a lista de importacoes inteira
    # (classe S-592/S-583, que ja cobriram QuestionOut/MapaOut —
    # o SourceOut ficou). Degrada so o campo sujo: texto vira
    # vazio, ano numerico vale como numero e lixo vale None.
    @field_validator("original_name", "status", "created_at",
                     "banca", "orgao", "cargo", "nivel", "fonte",
                     mode="before")
    @classmethod
    def _texto_legado_vira_vazio(cls, valor):
        return valor if isinstance(valor, str) else ""

    @field_validator("ano", mode="before")
    @classmethod
    def _ano_legado(cls, valor):
        if isinstance(valor, bool) or valor is None:
            return None
        if isinstance(valor, int):
            return valor
        if isinstance(valor, float):
            return int(valor) if math.isfinite(valor) else None
        if isinstance(valor, str):
            texto = valor.strip()
            digitos = texto[1:] if texto[:1] in ("+", "-") else texto
            if digitos.isascii() and digitos.isdigit() \
                    and len(digitos) <= 18:
                return int(texto)
        return None

    @field_validator("prova_oficial", mode="before")
    @classmethod
    def _prova_oficial_legado(cls, valor):
        # S-616: so afirmativo explicito marca oficial; "false"
        # em texto/2/lixo nao inventa selo de prova oficial.
        if isinstance(valor, bool):
            return valor
        if isinstance(valor, (int, float)):
            return valor == 1
        return isinstance(valor, str) and valor.strip().lower() in (
            "true", "1", "sim")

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
    # S-133: url com teto generoso (allowlist de host segue no
    # handler); content sem teto de proposito (texto oficial
    # inteiro, rota so admin).
    url: Optional[str] = Field(default=None, max_length=2048)
    content: Optional[str] = None

class GerarQuestoesIn(BaseModel):
    # S-127: tetos generosos (selecao real cabe folgada); sem eles a
    # rota publica do banco varria selecao/lista gigante a cada pedido.
    articles: str = Field(default="", max_length=4000)
    # S-148: faixa generosa (servicos recusam fora de 1..20 com
    # mensagem amigavel, preservada de 21 a 200).
    quantidade: int = Field(default=10, ge=-200, le=200)
    novo: bool = False  # True = ignorar cache e gerar questões novas
    # banco do Spider: não repetir as já vistas
    excluir_ids: list[Annotated[str, Field(max_length=64)]] = Field(
        default=[], max_length=2000)

    @field_validator("quantidade", mode="before")
    @classmethod
    def _sem_bool(cls, valor):
        return _recusar_bool(valor)

class RegistrarIn(BaseModel):
    # S-132: tetos generosos (email_valido ja recusa >254, nome e
    # truncado em 80 e termos_versao e ignorado no cadastro). S-152:
    # senha com teto generoso de 10240 (10x o SENHA_MAX 1024); o
    # intermediario preserva a recusa amigavel do handler e o absurdo
    # nao e parseado inteiro antes dela.
    email: str = Field(default="", max_length=320)
    senha: str = Field(default="", max_length=10240)
    nome: Optional[str] = Field(default=None, max_length=1000)
    aceitou_termos: bool = False
    termos_versao: Optional[str] = Field(default=None, max_length=32)

class EntrarIn(BaseModel):
    email: str = Field(default="", max_length=320)  # S-132
    senha: str = Field(default="", max_length=10240)  # S-152: 10x SENHA_MAX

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
    # S-415: flag do servidor; cronograma pessoal so na principal
    cronograma_pessoal: bool = False
    # S-737 comercial: direito de acesso (compra Kiwify/admin) p/ a tela
    acesso_liberado: bool = False
    acesso_ate: Optional[str] = None
    checkout_url: str = ""

    # S-511: conta legada com NULL/nao-texto em campo texto
    # derrubava login/me com ValidationError (classe S-498);
    # degrada so o campo sujo p/ vazio na leitura.
    @field_validator("email", "nome", "tema", "foto",
                     "termos_versao", mode="before")
    @classmethod
    def _texto_legado_vira_vazio(cls, valor):
        return valor if isinstance(valor, str) else ""

class AuthOut(BaseModel):
    token: str
    usuario: UsuarioOut
    expira_em: str

class ReivindicarIn(BaseModel):
    # S-133: handler ja exige regex 8-64; teto evita regex em gigante.
    aluno: str = Field(default="", max_length=64)  # id local (sem 'aluno:')

class CronogramaIn(BaseModel):
    # S-129: teto generoso (uso real: dezenas de datas "AAAA-MM-DD");
    # sem ele lista gigante era varrida/ordenada a cada PUT /cronograma.
    datas: list[Annotated[str, Field(max_length=10)]] = Field(
        default=[], max_length=1000)

_MS_MAX = 253402300799999  # 9999-12-31 em ms (faixa do S-148)


def _cortar_atualizado_em(valor):
    # S-184: atualizadoEm absurdo corta na faixa em vez de recusar
    # 422 (S-148). E carimbo de sincronia: um item corrompido
    # derrubava o lote inteiro do PUT /estado e o front repetia o
    # sync em loop; o handler (_quando_sync) ja corta em
    # agora+5min, contrato antigo do lote1. String numerica
    # gigante corta pelo tamanho, sem converter o inteiro.
    if isinstance(valor, bool):
        # S-215: atualizadoEm=true virava carimbo 1; bool vale
        # 0 (carimbo velho, nao sobrescreve o bom) sem recusar
        # a sincronia, padrao S-184.
        return 0
    if isinstance(valor, int):
        return max(-_MS_MAX, min(valor, _MS_MAX))
    if isinstance(valor, float):
        # S-300: NaN/inf (JSON aceita 1e999) derrubava o lote inteiro
        # com 422; corta como o inteiro absurdo do S-184.
        if math.isnan(valor):
            return 0
        if math.isinf(valor):
            return _MS_MAX if valor > 0 else -_MS_MAX
        # S-474: fracionario (123.9) devolvido cru recusava o lote
        # inteiro com 422 no campo int; trunca p/ o ms inteiro.
        return int(max(-_MS_MAX, min(valor, _MS_MAX)))
    if isinstance(valor, str):
        texto = valor.strip()
        sinal = -1 if texto.startswith("-") else 1
        digitos = texto[1:] if texto[:1] in ("+", "-") else texto
        if digitos.isdigit() and len(digitos) > 15:
            return sinal * _MS_MAX
    return valor


class CronometroIn(BaseModel):
    # S-149: teto generoso de chaves (uso real: poucas; handler recusa
    # serializado >20000 com 400 amigavel, preservado no intermediario).
    estado: Optional[dict] = Field(default=None, max_length=200)  # None = encerrado (túmulo, não ressuscita)
    # S-148 faixa ms ate 9999-12-31; S-184 absurdo corta na faixa
    # (handler corta em agora+5min), nao recusa a sincronia.
    atualizadoEm: int = Field(default=0, ge=-_MS_MAX, le=_MS_MAX)

    @field_validator("atualizadoEm", mode="before")
    @classmethod
    def _atualizado_em_cortado(cls, valor):
        return _cortar_atualizado_em(valor)

    @field_validator("estado")
    @classmethod
    def _estado_sem_absurdo(cls, valor):
        # S-151: teto de 10x o limite do handler (400 acima de 20000
        # serializado, preservado no intermediario); sem ele estado
        # absurdo era serializado inteiro no handler antes da recusa.
        if valor is None:
            return valor
        return _recusar_se_absurdo(
            valor, 200_000, "Estado do cronômetro inválido.")

class EstadoItemIn(BaseModel):
    valor: object = None
    atualizadoEm: int = Field(default=0, ge=-_MS_MAX,
                              le=_MS_MAX)  # S-148/S-184: idem acima

    @field_validator("atualizadoEm", mode="before")
    @classmethod
    def _atualizado_em_cortado(cls, valor):
        return _cortar_atualizado_em(valor)

    @field_validator("valor")
    @classmethod
    def _valor_sem_absurdo(cls, valor):
        # S-150: teto generoso de 10x o limite do handler (400 acima
        # de 400 mil serializado, preservado no intermediario); sem
        # ele valor absurdo era serializado inteiro no handler antes
        # da recusa.
        return _recusar_se_absurdo(
            valor, 4_000_000, "Item grande demais para sincronizar.")

class EstadoIn(BaseModel):
    # S-147: teto de 10x o limite do handler (400 acima de 80,
    # preservado); sem ele dicionario gigante era parseado inteiro.
    # S-150: chave real tem ate 88 caracteres ("bancoiq_" + 80);
    # teto de 10x, chave invalida curta segue ignorada no handler.
    itens: dict[Annotated[str, Field(max_length=880)],
                EstadoItemIn] = Field(default={}, max_length=800)

class PreferenciasIn(BaseModel):
    # S-133: tetos generosos (tema em lista, nome truncado em 80,
    # foto recusada >400 mil com mensagem amigavel no handler --
    # teto de 500 mil preserva essa mensagem).
    tema: Optional[str] = Field(default=None, max_length=32)
    nome: Optional[str] = Field(default=None, max_length=1000)
    foto: Optional[str] = Field(default=None, max_length=500_000)  # data URL; "" remove
    # S-149: idem CronometroIn.estado (handler le ~8 chaves e trunca).
    concurso: Optional[dict] = Field(default=None, max_length=100)  # concurso configurável da conta

    @field_validator("concurso")
    @classmethod
    def _concurso_sem_absurdo(cls, valor):
        # S-151: interior livre era varrido inteiro (materias/blocos/
        # topicos item a item) antes das truncagens do handler; teto
        # acima de qualquer corpo legitimo (2 MB), so absurdo recusa.
        if valor is None:
            return valor
        return _recusar_se_absurdo(
            valor, 4_000_000, "Concurso grande demais.")

class SimuladoIn(BaseModel):
    # Só para teste interno (cronômetro/entrega automática); a tela nunca
    # envia — o padrão é 3h do edital e valores acima disso são cortados.
    # S-148: faixa generosa (servico corta em 5..10800).
    duracao_segundos: Optional[int] = Field(default=None, ge=-108000,
                                            le=108000)

    @field_validator("duracao_segundos", mode="before")
    @classmethod
    def _sem_bool(cls, valor):
        return _recusar_bool(valor)

class SimuladoRespostaIn(BaseModel):
    # S-131: idem GabaritoIn (uma letra A-E ou null).
    resposta: Optional[str] = Field(default=None, max_length=8)  # A-E, ou null para desmarcar (voltar ao branco)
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

    # S-583: mapa legado com campo fora de tipo (BLOB/NULL,
    # tamanho em texto) derrubava a listagem inteira (classe
    # S-498/S-511); degrada so o campo sujo na leitura.
    @field_validator("titulo", "disciplina", "nome_original",
                     "content_type", "criado_em", "message",
                     mode="before")
    @classmethod
    def _texto_legado_vira_vazio(cls, valor):
        return valor if isinstance(valor, str) else ""

    @field_validator("tamanho", mode="before")
    @classmethod
    def _tamanho_legado(cls, valor):
        if isinstance(valor, bool) or valor is None:
            return 0
        if isinstance(valor, int):
            return max(0, valor)
        if isinstance(valor, float):
            return max(0, int(valor)) if math.isfinite(valor) else 0
        if isinstance(valor, str):
            texto = valor.strip()
            digitos = texto[1:] if texto[:1] in ("+", "-") else texto
            if digitos.isascii() and digitos.isdigit() \
                    and len(digitos) <= 18:
                return max(0, int(texto))
        return 0

class RecuperarSenhaIn(BaseModel):
    email: str = Field(default="", max_length=320)  # S-132

class RedefinirSenhaIn(BaseModel):
    # S-132: token real tem 64 caracteres (token_urlsafe(48)); sem
    # teto, texto gigante era hasheado e consultado no banco.
    token: str = Field(default="", max_length=256)
    nova_senha: str = Field(default="", max_length=10240)  # S-152

class AceitarTermosIn(BaseModel):
    # S-131: versao enviada e ignorada no aceite (grava a do servidor).
    versao: Optional[str] = Field(default=None, max_length=32)

class SessaoEstudoIniciarIn(BaseModel):
    # S-133: tetos generosos acima das truncagens do servico.
    client_id: Optional[str] = Field(default=None, max_length=128)  # idempotente
    tipo: str = Field(default="cronometro", max_length=32)
    disciplina: str = Field(default="", max_length=500)
    topico: str = Field(default="", max_length=500)
    # S-148: faixa generosa (servico corta em 0..43200).
    meta_segundos: Optional[int] = Field(default=None, ge=-432000,
                                         le=432000)
    iniciado_em: Optional[str] = Field(default=None, max_length=64)  # ISO c/ fuso

    @field_validator("meta_segundos", mode="before")
    @classmethod
    def _sem_bool(cls, valor):
        return _recusar_bool(valor)

class SessaoEstudoEncerrarIn(BaseModel):
    # S-148: faixa generosa (servico corta em 0..duracao bruta).
    pausas_segundos: int = Field(default=0, ge=-432000, le=432000)
    encerrado_em: Optional[str] = Field(default=None, max_length=64)  # ISO c/ fuso
    abandonada: bool = False

    @field_validator("pausas_segundos", mode="before")
    @classmethod
    def _sem_bool(cls, valor):
        return _recusar_bool(valor)


class LeiPropriaIn(BaseModel):
    """Lei cadastrada pelo proprio usuario (ciclo 52)."""
    titulo: str = Field(min_length=2, max_length=300)
    disciplina: str = Field(default="", max_length=160)
    texto: str = Field(default="", max_length=2000000)
    url: str = Field(default="", max_length=500)
