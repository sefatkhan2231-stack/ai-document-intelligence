
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "AI Document Intelligence System"
    DEBUG: bool = True

    DATABASE_URL: str
    REDIS_URL: str

    UPLOAD_DIR: str = "uploads"
    MAX_UPLOAD_SIZE_MB: int = 500

    ALLOWED_ORIGINS: str = "http://localhost:5173"

    EXTRACTION_PROVIDER: str = "rules"

    JWT_SECRET_KEY: str

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )


settings = Settings()
