"""All settings in one place. Values come from .env, so no key or URL is ever written in code."""
from datetime import date
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).parent.parent
TODAY = date(2027, 1, 4)  # fixed "today" of the demo data


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    llm_base_url: str = "http://localhost:11434/v1"
    llm_api_key: str = "ollama"
    chat_model: str = "qwen3.5:4b"
    fallback_model: str = ""          # used when the main model is down
    embed_base_url: str = "http://localhost:11434/v1"  # small model, stays local even when chat is in the cloud
    embed_api_key: str = "ollama"
    embed_model: str = "qwen3-embedding:0.6b"
    reasoning_effort: str = "none"
    jwt_secret: str = "dev-only-secret-dev-only-secret-0000"
    shop_db: Path = ROOT / "data" / "shop.db"          # business data
    copilot_db: Path = ROOT / "data" / "copilot.db"    # our own data: index, chats, traces


settings = Settings()
