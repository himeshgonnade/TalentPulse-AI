from functools import lru_cache
from pathlib import Path
import secrets
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict

_INSECURE_DEFAULT_SECRET = "change-this-to-a-long-random-secret-key-at-least-32-chars"
_EPHEMERAL_DEV_SECRET = secrets.token_hex(32)


class Settings(BaseSettings):
    APP_NAME: str = "TalentPulse AI"
    ENVIRONMENT: str = "development"  # "development" | "production" | "test"

    JWT_SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    DATABASE_URL: str = "sqlite:///./talentpulse.db"
    UPLOAD_DIR: str = "./uploads"
    MAX_RESUME_SIZE_MB: int = 5
    RATE_LIMIT_ENABLED: bool = True

    LLM_PROVIDER: str = "none"  # "none", "groq", "gemini"
    LLM_API_KEY: str = ""
    LLM_MODEL: str = ""

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parents[2] / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.strip().lower() == "production"

    @property
    def effective_jwt_secret(self) -> str:
        key = (self.JWT_SECRET_KEY or "").strip()
        is_placeholder = not key or key == _INSECURE_DEFAULT_SECRET or len(key) < 32
        if is_placeholder:
            if self.is_production:
                raise RuntimeError(
                    "JWT_SECRET_KEY must be set to a strong secret (>= 32 chars) in production."
                )
            return _EPHEMERAL_DEV_SECRET
        return key

    @property
    def cors_origins_list(self) -> List[str]:
        origins = [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]
        # Never allow wildcard '*' when allow_credentials=True
        return [o for o in origins if o != "*"]

    @property
    def upload_path(self) -> Path:
        p = Path(self.UPLOAD_DIR)
        p.mkdir(parents=True, exist_ok=True)
        return p


@lru_cache
def get_settings() -> Settings:
    return Settings()
