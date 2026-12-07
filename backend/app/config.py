"""Centralized environment configuration using pydantic-settings."""

from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

_ROOT_ENV = Path(__file__).resolve().parents[2] / ".env"


def _split_csv(value: str | list[str]) -> list[str]:
    """Split a comma-separated string into stripped non-empty items."""
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    return [item.strip() for item in value.split(",") if item.strip()]


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env."""

    model_config = SettingsConfigDict(
        env_file=(str(_ROOT_ENV), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "dev"
    secret_key: str = "change-me"
    invite_codes: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["code1", "code2", "code3"]
    )
    session_cookie_name: str = "sprechpath_session"
    session_max_age_seconds: int = 86400
    cookie_secure: bool = False
    login_rate_limit_max_attempts: int = 10
    login_rate_limit_window_seconds: int = 60
    max_concurrent_sessions: int = 3
    database_url: str = "sqlite:///./sprechpath.db"

    groq_api_key: str = ""
    groq_base_url: str = "https://api.groq.com/openai/v1"
    stt_provider: str = "groq"
    stt_model: str = "whisper-large-v3-turbo"
    stt_language: str = "de"
    stt_temperature: float = 0.0
    stt_prompt: str = (
        "Goethe-Zertifikat A2 Deutschprüfung. Vorstellung, Heimatstadt, "
        "Beruf, Hobby, Wochenende, Terminplanung."
    )
    stt_timeout_seconds: int = 20
    llm_models: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [
            "openai/gpt-oss-120b",
            "openai/gpt-oss-20b",
            "qwen/qwen3.8-27b",
        ]
    )
    llm_max_retries: int = 2
    llm_timeout_seconds: int = 20
    llm_max_history_turns: int = 8
    llm_rpm_limit: int = 30
    llm_tpm_limit: int = 8000
    llm_max_tokens: int = 256
    llm_temperature: float = 0.4
    llm_fallback_reply: str = "Entschuldigung, können Sie das bitte wiederholen?"

    tts_provider: str = "browser"
    tts_voice_lang: str = "de-DE"
    safety_check_enabled: bool = False
    safety_model: str = "meta-llama/llama-prompt-guard-2-86m"
    safety_timeout_seconds: int = 10
    min_user_talk_share: float = 0.4
    max_words_per_bot_turn: int = 25
    max_words_per_bot_sentence: int = 15
    ws_max_text_chars: int = 1000
    ws_min_audio_bytes: int = 1024
    ws_max_audio_bytes: int = 1572864
    card_bank_path: str = "content/a2_cards.json"
    teil1_cards_per_side: int = 4
    teil2_followup_questions: int = 2
    teil3_max_user_turns: int = 4
    report_max_tokens: int = 1024
    report_temperature: float = 0.2

    log_transcripts_at_info: bool = True
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:5173"]
    )
    backend_host: str = "127.0.0.1"
    backend_port: int = 8000

    @field_validator("invite_codes", "llm_models", "cors_origins", mode="before")
    @classmethod
    def _parse_csv_lists(cls, value: str | list[str]) -> list[str]:
        return _split_csv(value)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
