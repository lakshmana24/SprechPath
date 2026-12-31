"""Centralized environment configuration using pydantic-settings."""

from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

_REPO_ROOT = Path(__file__).resolve().parents[2]
_ROOT_ENV = _REPO_ROOT / ".env"


def resolve_repo_path(path_str: str) -> Path:
    """Resolve a path relative to the repository root if not already absolute."""
    candidate = Path(path_str)
    if candidate.is_absolute():
        return candidate
    return (_REPO_ROOT / candidate).resolve()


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
    registration_codes: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["reg-code1", "reg-code2"]
    )
    terms_version: str = "1"
    session_cookie_name: str = "rumzhi_session"
    session_max_age_seconds: int = 2592000
    cookie_secure: bool = False
    login_rate_limit_max_attempts: int = 10
    login_rate_limit_window_seconds: int = 60
    max_concurrent_sessions: int = 3
    database_url: str = "sqlite:///./rumzhi.db"

    groq_api_key: str = ""
    groq_base_url: str = "https://api.groq.com/openai/v1"
    stt_provider: str = "groq"
    stt_model: str = "whisper-large-v3-turbo"
    stt_language: str = "de"
    stt_auto_detect_language: bool = True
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
    # Phase 3 — Exam profiles & catalog
    default_profile_id: str = "de-goethe-a2"
    profiles_dir: str = "./backend/content/profiles"
    catalog_path: str = "./backend/content/catalog.json"

    # Legacy/override paths (resolved via profile when unset/default)
    card_bank_path: str = "content/profiles/de-goethe-a2/sprechen/a2_cards.json"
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

    # Phase 2 — Content pipeline & A2 checks
    allow_unapproved_content: bool = False
    content_dir: str = "./backend/content/profiles/de-goethe-a2"
    exports_dir: str = "./exports"
    content_model: str = "openai/gpt-oss-120b"
    solver_model: str = "qwen/qwen3.8-27b"
    content_max_tokens: int = 2048
    content_temperature: float = 0.5
    solver_temperature: float = 0.0
    content_daily_request_budget: int = 300
    content_target_sets_lesen: int = 10
    content_target_sets_hoeren: int = 10
    content_target_sets_schreiben: int = 10
    content_target_teil1_sets: int = 30
    content_target_teil2_topics: int = 25
    content_target_teil3_scenarios: int = 15
    a2_max_avg_sentence_words: float = 14.0
    a2_max_sentence_words: int = 20
    a2_banned_patterns: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [
            r"\bwäre\b|\bhätte\b|\bkönnte\b|\bmüsste\b|\bsollte\b|\bdürfte\b",
            r"\bwürde\s+(?!gern\b)\w+",
            r"\bworden\b",
        ]
    )

    # Phase 2 — Piper voices & audio cache
    voices_dir: str = "./voices"
    voices_config: str = "./backend/content/voices/de.json"
    piper_python: str = ""
    piper_length_scale_hoeren: float = 1.2
    piper_length_scale_speaking: float = 1.1
    piper_timeout_seconds: int = 15
    partner_names_female: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["Anna", "Lena", "Marie"]
    )
    partner_names_male: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["Lukas", "Jonas", "Felix"]
    )
    partner_names_neutral: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["Alex", "Kim", "Robin"]
    )
    examiner_name_female: str = "Frau Weber"
    examiner_name_male: str = "Herr Weber"
    examiner_name_neutral: str = "Weber"
    audio_cache_dir: str = "./audio_cache"
    audio_cache_max_mb: int = 500
    hoeren_pause_between_turns_ms: int = 600
    hoeren_pause_before_repeat_ms: int = 4000

    # Phase 2 — Timers, scoring & E2E test mode
    exam_timer_lesen_min: int = 30
    exam_timer_hoeren_min: int = 30
    exam_timer_schreiben_min: int = 30
    exam_time_scale: float = Field(default=1.0, ge=1.0)
    pass_total: int = 60
    pass_written_min: int = 45
    pass_oral_min: int = 15
    score_scale_factor: float = 1.25
    sprechen_score_formula: str = "default"
    fake_providers: bool = False

    # Phase 3 — Simulations (M26)
    sim_max_learner_turns: int = 14
    sim_hints_enabled: bool = True

    @field_validator(
        "invite_codes",
        "registration_codes",
        "llm_models",
        "cors_origins",
        "a2_banned_patterns",
        "partner_names_female",
        "partner_names_male",
        "partner_names_neutral",
        mode="before",
    )
    @classmethod
    def _parse_csv_lists(cls, value: str | list[str]) -> list[str]:
        return _split_csv(value)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
