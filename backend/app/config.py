from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    database_url: str = "sqlite:///./dpequestoes.db"
    upload_dir: str = "./storage/uploads"
    max_upload_mb: int = 40
    cors_origins: str = "http://localhost:3000"
    # Só previews do próprio projeto (bancoiq-<hash/branch>-<equipe>),
    # nunca qualquer *.vercel.app com credenciais. Se a equipe mudar,
    # ajuste CORS_ORIGIN_REGEX no Render para o sufixo exato dela.
    cors_origin_regex: str = r"https://bancoiq-[a-z0-9]+(?:-[a-z0-9]+)*\.vercel\.app"
    # Leitura por IA (opcional). Sem chave, o app usa só o leitor automático gratuito.
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-haiku-5-5"
    # Alternativa gratuita: Google Gemini (camada grátis do Google AI Studio, com limite de uso)
    gemini_api_key: str = ""
    gemini_model: str = "gemini-flash-latest"
    # modelo rápido p/ gerar questões da lei seca (fallback p/ o de cima se recusar)
    gemini_model_fast: str = "gemini-flash-lite-latest"
    # "auto": IA só quando o leitor automático não der conta; "always": sempre IA; "never": nunca
    ai_mode: str = "auto"
    # Seed do acervo auditado (332 questões) na inicialização. SEED_ACERVO=false desativa.
    seed_acervo: bool = True
    # Recuperação de senha por e-mail (opcional, camada grátis de qualquer
    # provedor SMTP). Sem SMTP_HOST configurado, o endpoint responde de
    # forma honesta que a entrega está indisponível — nunca finge envio.
    # Variáveis: SMTP_HOST, SMTP_PORT (587 STARTTLS ou 465 SSL),
    # SMTP_USER, SMTP_PASSWORD, SMTP_FROM, APP_URL (base do link de reset).
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    app_url: str = "https://bancoiq.vercel.app"
    # Supabase Auth (login com Google). O banco já é Supabase; para o botão
    # Google funcionar, ativar o provider no painel e preencher estas duas.
    supabase_url: str = ""
    supabase_anon_key: str = ""
    # Dono(s) do acervo base (admin): e-mails separados por vírgula em
    # ADMIN_EMAILS no ambiente do servidor (ex.: Render). Não é credencial
    # nova: é só a lista de contas já existentes que podem gerenciar a
    # base compartilhada. Vazio = regra antiga (menor User.id), para não
    # trancar o dono atual antes de a variável ser configurada. Ao
    # configurar, inclua o e-mail da conta do dono (John) na lista.
    admin_emails: str = ""
    # S-737 comercial Kiwify: token do webhook (chave do HMAC-SHA1 da
    # assinatura, doc oficial) e link de checkout do produto. Vazios =
    # webhook recusa tudo (503) e a tela de venda nao mostra botao falso.
    # Preencher so no painel do servidor (Render), nunca no codigo/chat.
    kiwify_webhook_token: str = ""
    kiwify_checkout_url: str = ""
    model_config = SettingsConfigDict(env_file="../.env", extra="ignore")

settings = Settings()
