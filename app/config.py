from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    database_url: str = "sqlite:///./dpequestoes.db"
    upload_dir: str = "./storage/uploads"
    max_upload_mb: int = 40
    cors_origins: str = "http://localhost:3000"
    cors_origin_regex: str = r"https://.*\.vercel\.app"
    model_config = SettingsConfigDict(env_file="../.env", extra="ignore")

settings = Settings()
