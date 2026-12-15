from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    database_url: str = "sqlite:///./dpequestoes.db"
    upload_dir: str = "./storage/uploads"
    max_upload_mb: int = 40
    cors_origins: str = "http://localhost:3000"
    cors_origin_regex: str = r"https://.*\.vercel\.app"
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
    model_config = SettingsConfigDict(env_file="../.env", extra="ignore")

settings = Settings()
