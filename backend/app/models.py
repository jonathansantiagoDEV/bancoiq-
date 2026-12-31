import enum
from datetime import datetime
from sqlalchemy import String, Text, Integer, BigInteger, Boolean, DateTime, ForeignKey, Enum, UniqueConstraint, LargeBinary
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
    # Metadados de prova informados na importação (Fase 1 "Provas anteriores"):
    # etiquetam todas as questões do arquivo e sobrevivem a reprocessar.
    banca: Mapped[str] = mapped_column(String(80), default="")
    ano: Mapped[int | None] = mapped_column(Integer, nullable=True)
    orgao: Mapped[str] = mapped_column(String(160), default="")
    cargo: Mapped[str] = mapped_column(String(160), default="")
    nivel: Mapped[str] = mapped_column(String(20), default="")  # medio | superior | ""
    fonte: Mapped[str] = mapped_column(String(30), default="")  # oficial_fcc | inedita | material_john | ""
    prova_oficial: Mapped[bool] = mapped_column(Boolean, default=False)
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
    # Banca só quando informada: site é p/ qualquer concurso, sem
    # presumir FCC (vazio = não informado, nunca inventado).
    exam_board: Mapped[str] = mapped_column(String(80), default="")
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Metadados de prova (Fase 1): vazio = não informado, nunca inventado.
    orgao: Mapped[str] = mapped_column(String(160), default="", index=True)
    cargo: Mapped[str] = mapped_column(String(160), default="")
    nivel: Mapped[str] = mapped_column(String(20), default="", index=True)  # medio | superior | ""
    fonte: Mapped[str] = mapped_column(String(30), default="", index=True)  # oficial_fcc | inedita | material_john | ""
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
    # P0.3: questão sem par no reprocessar é arquivada (histórico preservado),
    # fora do acervo resolvível. Coluna criada em produção via
    # saneamento.garantir_colunas; precisa estar no modelo, senão
    # Question.arquivada quebra com AttributeError (v17.14b).
    arquivada: Mapped[bool] = mapped_column(Boolean, default=False)
    review_reasons: Mapped[str] = mapped_column(Text, default="")
    original_subject: Mapped[str] = mapped_column(String(160), default="")  # rótulo antigo, antes do edital
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class Attempt(Base):
    __tablename__ = "attempts"
    # Modo offline: client_id é o id gerado no aparelho para cada resposta.
    # (owner_id, client_id) único torna a sincronização idempotente:
    # reenviar a fila não duplica tentativa nem revisão espaçada.
    __table_args__ = (UniqueConstraint("owner_id", "client_id", name="uq_attempt_owner_client"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(120), index=True, default="local-dev")
    client_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id"))
    selected_option: Mapped[str | None] = mapped_column(String(1), nullable=True)
    is_correct: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    elapsed_seconds: Mapped[int] = mapped_column(Integer, default=0)
    timed_out: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class RevisaoEspacada(Base):
    """Fila de revisão espaçada do aluno: questão errada volta em
    1, 3, 7 e 15 dias; acertar vencida avança o intervalo, errar reinicia
    e acertar no intervalo de 15 dias conclui (sai da fila). Uma linha por
    questão e dono — nunca duplica. Dono no padrão do progresso:
    'user:<id>' logado ou 'aluno:<id>' visitante."""
    __tablename__ = "revisao_espacada"
    __table_args__ = (UniqueConstraint("owner_id", "question_id", name="uq_revisao_owner_questao"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(120), index=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id"), index=True)
    etapa: Mapped[int] = mapped_column(Integer, default=0)  # 0=1d, 1=3d, 2=7d, 3=15d
    vencimento: Mapped[datetime] = mapped_column(DateTime, index=True)
    acertos_seguidos: Mapped[int] = mapped_column(Integer, default=0)
    erros: Mapped[int] = mapped_column(Integer, default=0)
    concluida: Mapped[bool] = mapped_column(Boolean, default=False)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class Simulado(Base):
    """Simulado estilo prova DPE-PB (Fase 4): 20 Gerais peso 1 + 40
    Específicos peso 2 = nota máxima 100, 3 horas. Dono no padrão do
    progresso: 'user:<id>' logado ou 'aluno:<id>' visitante. O estado
    (respostas/marcações) fica no servidor: fechar a página e voltar
    retoma onde parou, com o relógio correndo pelo prazo gravado."""
    __tablename__ = "simulados"
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(120), index=True)
    status: Mapped[str] = mapped_column(String(20), default="em_andamento", index=True)  # em_andamento | entregue | abandonado
    iniciado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    prazo_em: Mapped[datetime] = mapped_column(DateTime)
    entregue_em: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    duracao_segundos: Mapped[int] = mapped_column(Integer, default=3 * 60 * 60)
    tempo_usado_segundos: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tempo_esgotado: Mapped[bool] = mapped_column(Boolean, default=False)
    nota: Mapped[int | None] = mapped_column(Integer, nullable=True)  # pontos ponderados
    nota_maxima: Mapped[int] = mapped_column(Integer, default=100)
    acertos_gerais: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_gerais: Mapped[int] = mapped_column(Integer, default=0)
    acertos_especificos: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_especificos: Mapped[int] = mapped_column(Integer, default=0)
    composicao: Mapped[str] = mapped_column(Text, default="{}")  # JSON: composição real montada


class SimuladoQuestao(Base):
    __tablename__ = "simulado_questoes"
    __table_args__ = (UniqueConstraint("simulado_id", "ordem", name="uq_simulado_ordem"),
                      UniqueConstraint("simulado_id", "question_id", name="uq_simulado_questao"))
    id: Mapped[int] = mapped_column(primary_key=True)
    simulado_id: Mapped[int] = mapped_column(ForeignKey("simulados.id"), index=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id"), index=True)
    ordem: Mapped[int] = mapped_column(Integer)  # 1..60, como na prova
    bloco: Mapped[str] = mapped_column(String(20))  # gerais | especificos
    peso: Mapped[int] = mapped_column(Integer, default=1)
    resposta: Mapped[str | None] = mapped_column(String(1), nullable=True)
    marcada_revisar: Mapped[bool] = mapped_column(Boolean, default=False)
    acertou: Mapped[bool | None] = mapped_column(Boolean, nullable=True)  # só após entregar
    attempt_id: Mapped[int | None] = mapped_column(Integer, nullable=True)  # tentativa gerada na entrega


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
    # Ciclo 52: lei cadastrada pelo proprio usuario (titulo/disciplina
    # dele); linhas do acervo base ficam vazias, intocadas.
    titulo: Mapped[str] = mapped_column(String(300), default="")
    disciplina: Mapped[str] = mapped_column(String(160), default="")

class User(Base):
    """Conta do aluno: o progresso (attempts.owner_id = 'user:<id>') acompanha
    a conta em qualquer dispositivo. Senha só como hash com salt."""
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)  # normalizado (minúsculas)
    name: Mapped[str] = mapped_column(String(80), default="")
    password_hash: Mapped[str] = mapped_column(String(255))
    # E-mail provado como sendo da pessoa (login Google confirmado ou vínculo
    # com a senha atual). Conta criada por senha nasce False: sem isto, um
    # estranho cadastra o e-mail alheio e o dono cai na conta dele ao entrar
    # pelo Google (sequestro P0.1).
    email_verificado: Mapped[bool] = mapped_column(Boolean, default=False)
    # S-261: True = pessoa conhece a senha (cadastro, vinculo Google
    # provando a senha, redefinir); False = conta so Google (senha
    # aleatoria desconhecida); NULL = legada, anterior a marca.
    # Excluir conta com senha definida exige a senha, nao so o e-mail.
    senha_definida: Mapped[bool | None] = mapped_column(Boolean, nullable=True, default=None)
    tema: Mapped[str] = mapped_column(String(20), default="automatico")  # claro | escuro | automatico
    foto_perfil: Mapped[str] = mapped_column(Text, default="")  # data URL JPEG 256x256 (pequena)
    concurso_json: Mapped[str] = mapped_column(Text, default="")  # concurso da conta (nome/cargo/banca/data/matérias) em JSON
    # Aceite dos termos de uso: versão aceita + quando (vazio = ainda não
    # registrado; contas antigas não são bloqueadas, a tela pede o aceite).
    termos_versao: Mapped[str] = mapped_column(String(20), default="")
    termos_aceitos_em: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class CronogramaProgresso(Base):
    """Dias do cronograma concluídos/pulados por conta (sincroniza entre
    aparelhos; login nunca reseta). datas = JSON lista de ISO."""
    __tablename__ = "cronograma_progresso"
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    datas: Mapped[str] = mapped_column(Text, default="[]")
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class CronometroEstado(Base):
    """Estado do cronômetro por conta: pausar no PC e abrir no celular
    logado continua fase/restante/disciplina. atualizado_em_ms decide
    conflito (mais recente vence); estado_json 'null' = encerrado."""
    __tablename__ = "cronometro_estado"
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    estado_json: Mapped[str] = mapped_column(Text, default="null")
    atualizado_em_ms: Mapped[int] = mapped_column(BigInteger, default=0)

class EstadoConta(Base):
    """Estado do app por conta (mural, planejamento, flashcards, tela,
    preferências...): uma linha por chave, mais recente vence. O que já
    tem tabela própria (questões, mapas, destaques, cronômetro) não
    passa por aqui."""
    __tablename__ = "estado_conta"
    __table_args__ = (UniqueConstraint("owner_id", "chave"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(120), index=True)
    chave: Mapped[str] = mapped_column(String(120))
    valor_json: Mapped[str] = mapped_column(Text, default="null")
    atualizado_em_ms: Mapped[int] = mapped_column(BigInteger, default=0)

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

class DestaqueTexto(Base):
    """Marcador de texto do aluno (lei seca e questões), sincronizado com a
    conta: logado, aparece em qualquer aparelho; visitante, fica no dono
    'aluno:<id>' e migra para a conta no reivindicar, sem duplicar.
    client_id é gerado no aparelho; (owner_id, client_id) único torna a
    sincronização idempotente. scope identifica o trecho: 'lei:<lei>:<linha>'
    ou 'q:<questao>:enunciado'/'q:<questao>:alt:<letra>'. grupo liga os
    segmentos de uma seleção que atravessa linhas/parágrafos."""
    __tablename__ = "destaques_texto"
    __table_args__ = (UniqueConstraint("owner_id", "client_id", name="uq_destaque_owner_client"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(120), index=True)
    client_id: Mapped[str] = mapped_column(String(80), index=True)
    grupo: Mapped[str] = mapped_column(String(80), default="", index=True)
    scope: Mapped[str] = mapped_column(String(160), index=True)
    rotulo: Mapped[str] = mapped_column(String(200), default="")  # lei/matéria, p/ lista geral
    inicio: Mapped[int] = mapped_column(Integer, default=0)
    fim: Mapped[int] = mapped_column(Integer, default=0)
    cor: Mapped[str] = mapped_column(String(20), default="amarelo")
    texto: Mapped[str] = mapped_column(Text, default="")
    contexto_antes: Mapped[str] = mapped_column(String(80), default="")
    contexto_depois: Mapped[str] = mapped_column(String(80), default="")
    nota: Mapped[str] = mapped_column(Text, default="")
    # Barra "Comentários" (estilo Foxit): tipo da anotação e dados livres
    # em JSON (geometria de desenho/área/caixa/balão/nota). Registros
    # antigos nascem 'destaque' com dados vazio — nada se perde.
    tipo: Mapped[str] = mapped_column(String(20), default="destaque")
    dados: Mapped[str] = mapped_column(Text, default="")
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class NotaTopico(Base):
    """Nota enxuta do aluno por disciplina/tópico (cockpit do tópico).
    Uma por dono+disciplina+tópico; sincroniza com a conta pelo mesmo
    padrão de dono do progresso ('user:<id>' ou 'aluno:<id>')."""
    __tablename__ = "notas_topico"
    __table_args__ = (UniqueConstraint("owner_id", "disciplina", "topico",
                                       name="uq_nota_topico_owner"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(120), index=True)
    disciplina: Mapped[str] = mapped_column(String(120), index=True)
    topico: Mapped[str] = mapped_column(String(160), index=True)
    texto: Mapped[str] = mapped_column(Text, default="")
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ItemRevisao(Base):
    """Card de revisão do ciclo erro→aprendizado e grifo→revisão.

    tipo='erro': nasce automaticamente quando o aluno erra a questão
    (ref = id da questão); tipo='grifo': nasce quando ele manda um
    destaque da lei/questão para revisar (ref = client_id/grupo do
    destaque). Único por dono+tipo+ref: nunca duplica. Intervalos
    1/3/7/15 dias, como a revisão espaçada de questões."""
    __tablename__ = "itens_revisao"
    __table_args__ = (UniqueConstraint("owner_id", "tipo", "ref",
                                       name="uq_item_revisao_owner"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(120), index=True)
    tipo: Mapped[str] = mapped_column(String(20), index=True)  # erro | grifo
    ref: Mapped[str] = mapped_column(String(120), index=True)
    titulo: Mapped[str] = mapped_column(Text, default="")
    disciplina: Mapped[str] = mapped_column(String(120), default="", index=True)
    topico: Mapped[str] = mapped_column(String(160), default="")
    etapa: Mapped[int] = mapped_column(Integer, default=0)  # 0=1d, 1=3d, 2=7d, 3=15d
    vencimento: Mapped[datetime] = mapped_column(DateTime, index=True)
    concluido: Mapped[bool] = mapped_column(Boolean, default=False)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class LeituraAudioCache(Base):
    """Cache dos áudios de leitura das questões, guardado no banco
    (não no disco/memória do servidor). Chave = SHA-256 do texto;
    revisitar a questão não sintetiza de novo. Tamanho total limitado
    com limpeza dos menos usados (ver services/leitura_voz.py).
    Nome da tabela mantido para preservar o cache já existente."""
    __tablename__ = "comandante_audio_cache"
    hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    media_type: Mapped[str] = mapped_column(String(40), default="audio/mpeg")
    tamanho: Mapped[int] = mapped_column(Integer, default=0)
    dados: Mapped[bytes] = deferred(mapped_column(LargeBinary))
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    ultimo_uso: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)

class QuestoesGeradasCache(Base):
    """Cache persistente das questões geradas dos artigos (Supabase):
    repetir a mesma seleção não gasta chamada da camada grátis nem
    depois de redeploy. Chave = hash lei+seleção+quantidade+texto."""
    __tablename__ = "questoes_geradas_cache"
    hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    dados: Mapped[str] = mapped_column(Text, default="")  # JSON do resultado
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    ultimo_uso: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class BancoUsuario(Base):
    """Banco pessoal de questões: conta/visitante novo começa ZERADO.
    O acervo base compartilhado (owner 'local-dev', seed + lotes + oficiais
    já importadas pelo dono original) só aparece para quem ativar
    explicitamente (grátis, um toque) — nunca pré-populado como se fosse
    da pessoa. Questões importadas pela própria pessoa têm
    owner_id = dono dela e nunca vazam para outra conta."""
    __tablename__ = "banco_usuario"
    owner_id: Mapped[str] = mapped_column(String(120), primary_key=True)
    base_ativada: Mapped[bool] = mapped_column(Boolean, default=False)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    ativado_em: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

class PasswordResetToken(Base):
    """Token de recuperação de senha: no banco fica só o SHA-256, com
    validade curta e uso único. Pedir um novo invalida os anteriores."""
    __tablename__ = "password_reset_tokens"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class SessaoEstudo(Base):
    """Sessão do cronômetro de estudos gravada no servidor.

    O aparelho avisa iniciar/encerrar; a duração é calculada no servidor
    (encerrado - iniciado - pausas), nunca aceita pronta do cliente, para
    o total de horas não depender de relógio adulterado nem sumir ao
    trocar de aparelho. client_id (gerado no aparelho) torna iniciar/
    encerrar idempotentes: reenviar a mesma chamada não duplica sessão.
    Dono no padrão do progresso: 'user:<id>' ou 'aluno:<id>'."""
    __tablename__ = "sessoes_estudo"
    __table_args__ = (UniqueConstraint("owner_id", "client_id",
                                       name="uq_sessao_estudo_owner_client"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(120), index=True)
    client_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    tipo: Mapped[str] = mapped_column(String(30), default="cronometro")  # cronometro | bloco | livre
    disciplina: Mapped[str] = mapped_column(String(120), default="")
    topico: Mapped[str] = mapped_column(String(160), default="")
    status: Mapped[str] = mapped_column(String(20), default="em_andamento", index=True)  # em_andamento | encerrada | abandonada
    iniciado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    encerrado_em: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    pausas_segundos: Mapped[int] = mapped_column(Integer, default=0)
    duracao_segundos: Mapped[int | None] = mapped_column(Integer, nullable=True)
    meta_segundos: Mapped[int | None] = mapped_column(Integer, nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ClassificacaoBackup(Base):
    """Imagem anterior de cada questão classificada (reversível linha a
    linha). Criada na classificação autorizada das 'A classificar'."""
    __tablename__ = "classificacao_backup"
    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(Integer, index=True)
    owner_id: Mapped[str] = mapped_column(String(120), index=True, default="")
    subject_antes: Mapped[str] = mapped_column(String(160), default="")
    topic_antes: Mapped[str] = mapped_column(String(200), default="")
    subject_depois: Mapped[str] = mapped_column(String(160), default="")
    topic_depois: Mapped[str] = mapped_column(String(200), default="")
    evidencia: Mapped[str] = mapped_column(String(60), default="")
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ClassificacaoRelatorio(Base):
    """Relatório agregado de UMA rodada de classificação (contagens,
    sem enunciado nem dado pessoal). Uma linha por rodada aplicada;
    histórico nunca sobrescrito (P0 v17.17j)."""
    __tablename__ = "classificacao_relatorio"
    id: Mapped[int] = mapped_column(primary_key=True)
    dados: Mapped[str] = mapped_column(Text, default="")
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class AcessoComercial(Base):
    """S-737: direito de acesso pago, preso ao e-mail da compra (Kiwify).
    Uma linha por e-mail normalizado; webhook atualiza status/prazo.
    Conta principal/admin nao depende desta tabela (sempre liberada)."""
    __tablename__ = "acesso_comercial"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(30), default="sem_acesso")  # ativo | cancelado | reembolsado | chargeback | sem_acesso
    acesso_ate: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)  # None + ativo = sem prazo (pagamento unico/vitalicio)
    origem: Mapped[str] = mapped_column(String(30), default="kiwify")
    subscription_id: Mapped[str] = mapped_column(String(80), default="")
    order_id: Mapped[str] = mapped_column(String(80), default="")
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class WebhookEvento(Base):
    """S-737: idempotencia de webhook (order_id+evento, doc Kiwify:
    assinatura nao protege contra replay; dedup e a protecao)."""
    __tablename__ = "webhook_eventos"
    id: Mapped[int] = mapped_column(primary_key=True)
    chave: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    processado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
