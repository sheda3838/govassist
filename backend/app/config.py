from pathlib import Path
from typing import Literal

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
    # Where the web app runs: reminder emails link back to the journey here.
    app_url: str = "http://localhost:3000"

    # SecretStr keeps credentials out of logs and tracebacks.
    mongodb_uri: SecretStr = SecretStr("mongodb://localhost:27017")
    mongodb_db: str = "govassist"
    gemini_api_key: SecretStr = SecretStr("")
    # flash-lite first: on 2 Dec the larger models were overloaded on every live test while
    # flash-lite answered in about a second. The larger models stay as backups.
    gemini_model: str = "gemini-3.5-flash-lite"
    # Backups, tried in order when the main model is overloaded (comma-separated; empty = none).
    # Each is a different model, not a different key: overload is per model, for everyone.
    gemini_fallback_models: str = "gemini-3.8-flash,gemini-3.5-flash"
    gemini_embedding_model: str = "gemini-embedding-2"
    embedding_dims: int = 768
    # Give up on a question after this long rather than leave the citizen waiting.
    assistant_timeout_seconds: int = 60
    # A model silent for this long before it starts answering is treated as busy, so the backups
    # still have time inside the overall limit. Tool calls (and a specialist at work) count as
    # activity. The last model gets whatever time is left.
    assistant_attempt_seconds: int = 25
    # "single": one orchestrator with the four tools (the proven setup).
    # "multi": the orchestrator hands passport questions to the passport specialist (GA-043).
    agent_mode: Literal["single", "multi"] = "single"
    automation_key: SecretStr = SecretStr("")


settings = Settings()
