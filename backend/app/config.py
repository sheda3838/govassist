from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    # .env lives at the repo root; a backend/.env (if any) overrides it.
    model_config = SettingsConfigDict(
        env_file=(REPO_ROOT / ".env", BACKEND_DIR / ".env"),
        extra="ignore",
    )

    app_name: str = "GovAssist API"
    cors_origins: str = "http://localhost:3000"

    # SecretStr keeps credentials out of logs and tracebacks.
    mongodb_uri: SecretStr = SecretStr("mongodb://localhost:27017")
    mongodb_db: str = "govassist"
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = "gemini-3.8-flash"
    # Used when the main model is overloaded; empty disables the retry.
    gemini_fallback_model: str = "gemini-3.5-flash"
    gemini_embedding_model: str = "gemini-embedding-2"
    embedding_dims: int = 768
    # Give up on a question after this long rather than leave the citizen waiting.
    assistant_timeout_seconds: int = 60
    automation_key: SecretStr = SecretStr("")


settings = Settings()
