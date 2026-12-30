"""Data-driven exam profile, catalog, and prompt-pack schemas and loaders."""

from functools import lru_cache
import json
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.config import Settings, resolve_repo_path

ModuleType = Literal["reading", "listening", "writing", "speaking"]

GENERIC_MODULE_LABELS: dict[str, str] = {
    "reading": "Reading",
    "listening": "Listening",
    "writing": "Writing",
    "speaking": "Speaking",
}


class CatalogLevel(BaseModel):
    """Single exam level entry in catalog.json."""

    code: str = Field(min_length=1)
    name: str = Field(min_length=1)
    profile_id: str = Field(min_length=1)
    available: bool = False


class CatalogExam(BaseModel):
    """Single exam entry grouped under a language."""

    code: str = Field(min_length=1)
    name: str = Field(min_length=1)
    levels: list[CatalogLevel] = Field(min_length=1)


class CatalogLanguage(BaseModel):
    """Single language entry at the top level of catalog.json."""

    code: str = Field(min_length=1)
    name: str = Field(min_length=1)
    native_name: str | None = None
    exams: list[CatalogExam] = Field(min_length=1)


class CatalogFile(BaseModel):
    """Top-level catalog JSON describing all languages, exams, and levels."""

    default_profile_id: str = Field(min_length=1)
    languages: list[CatalogLanguage] = Field(min_length=1)

    def find_level_by_profile_id(self, profile_id: str) -> CatalogLevel | None:
        """Return the catalog level matching profile_id, or None if absent."""
        for lang in self.languages:
            for exam in lang.exams:
                for level in exam.levels:
                    if level.profile_id == profile_id:
                        return level
        return None

    def available_profile_ids(self) -> list[str]:
        """Return all profile IDs marked available=true in catalog order."""
        ids: list[str] = []
        for lang in self.languages:
            for exam in lang.exams:
                for level in exam.levels:
                    if level.available:
                        ids.append(level.profile_id)
        return ids


class ProfileLocaleConfig(BaseModel):
    """Speech-to-text, browser recognition, and TTS locale settings."""

    stt_language: str = Field(min_length=2)
    stt_prompt: str = ""
    speech_recognition_lang: str = Field(min_length=2)
    tts_voice_lang: str = Field(min_length=2)


class ProfileVoicePersonas(BaseModel):
    """Per-profile voice metadata path and gender-matched persona name pools."""

    config_path: str = Field(min_length=1)
    default_voices: list[str] = Field(default_factory=list)
    partner_names_female: list[str] = Field(min_length=1)
    partner_names_male: list[str] = Field(min_length=1)
    partner_names_neutral: list[str] = Field(min_length=1)
    examiner_name_female: str = Field(min_length=1)
    examiner_name_male: str = Field(min_length=1)
    examiner_name_neutral: str = Field(min_length=1)


class ProfileLanguageLimits(BaseModel):
    """Readability, brevity, and disallowed-structure checks for a profile's level."""

    max_avg_sentence_words: float = Field(gt=0)
    max_sentence_words: int = Field(gt=0)
    max_words_per_bot_turn: int = Field(gt=0)
    max_words_per_bot_sentence: int = Field(gt=0)
    banned_patterns: list[str] = Field(default_factory=list)


class ProfileScoringRules(BaseModel):
    """Scoring scale factors, rubric reference, and pass thresholds for a profile."""

    scale_factor: float = Field(gt=0)
    pass_total: float = Field(ge=0)
    pass_written_min: float = Field(ge=0)
    pass_oral_min: float = Field(ge=0)
    written_max: float = Field(gt=0)
    oral_max: float = Field(gt=0)
    total_max: float = Field(gt=0)
    module_max_scaled: float = Field(gt=0)
    sprechen_score_formula: str = "default"
    schreiben_task_max_raw: float = Field(gt=0)
    schreiben_criterion_max: float = Field(gt=0)
    rubric_reference: str = ""


class MockExamStructure(BaseModel):
    """Full mock exam ordering, breaks, and estimated duration."""

    module_order: list[str] = Field(default_factory=list)
    break_minutes: int = Field(default=0, ge=0)
    estimated_minutes: int = Field(default=105, ge=5)


class ProfileModuleSpec(BaseModel):
    """Structure and display metadata for a single exam module."""

    id: str = ""
    enabled: bool = True
    label: str = ""
    display_name: str = ""
    native_term: str | None = None
    type: ModuleType | None = None
    description: str = ""
    allowed_modes: list[str] = Field(
        default_factory=lambda: ["practice", "exam", "mock"]
    )
    parts: int = Field(ge=1)
    expected_items: int = Field(ge=1)
    timer_minutes: int = Field(ge=1)
    max_raw: float = Field(gt=0)
    max_scaled: float = Field(gt=0)
    teil1_cards_per_side: int | None = None
    teil2_followup_questions: int | None = None
    teil3_max_user_turns: int | None = None

    def resolved_display_name(self) -> str:
        """Return profile display name, label, or generic English fallback for type."""
        if self.display_name.strip():
            return self.display_name.strip()
        if self.label.strip():
            return self.label.strip()
        if self.type and self.type in GENERIC_MODULE_LABELS:
            return GENERIC_MODULE_LABELS[self.type]
        return self.id.capitalize() if self.id else "Module"


class IntroCardPrompt(BaseModel):
    """Prompt metadata for the speaking intro card."""

    title: str = Field(min_length=1)
    prompts: list[str] = Field(min_length=1)


class ProfilePromptPack(BaseModel):
    """Language- and exam-specific prompt templates loaded from prompts.json."""

    common_safety_and_level_rules: str
    examiner_system_prompt: str
    partner_system_prompt: str
    examiner_role_lines: dict[str, str]
    examiner_role_body: str
    partner_intro_lines: dict[str, str]
    partner_role_body: str
    examiner_intro_labels: dict[str, str]
    intro_card: IntroCardPrompt
    schedule_free_label: str = "free"
    intro_opening_prompt: str
    intro_transition_to_teil1_prompt: str
    teil1_answer_and_ask_prompt: str
    teil1_ack_and_invite_next_prompt: str
    teil1_finish_to_teil2_prompt: str
    teil2_followup_prompt: str
    teil2_finish_to_teil3_prompt: str
    teil3_opening_proposal_prompt: str
    teil3_respond_prompt: str
    teil3_finish_prompt: str
    silent_turn_instruction: str
    low_talk_share_nudge: str
    brevity_retry_instruction: str
    user_utterance_wrapper: str
    llm_fallback_reply: str
    audition_sentence: str
    report_system_prompt: str
    report_user_prompt: str
    report_retry_prompt: str
    fallback_phrases: list[str] = Field(min_length=1)
    content_level_rules: str
    content_generator_system_prompt: str
    lesen_teil_prompts: dict[str, str]
    hoeren_teil_prompts: dict[str, str]
    schreiben_teil_prompts: dict[str, str]
    content_solver_system_prompt: str
    content_solver_user_prompt: str
    schreiben_eval_system_prompt: str
    schreiben_eval_user_prompt: str
    schreiben_eval_retry_prompt: str

    def format_examiner_system_prompt(
        self, *, gender: str, name: str, max_words: int
    ) -> str:
        """Build examiner system prompt matching assigned gender and name."""
        role_template = self.examiner_role_lines.get(
            gender, self.examiner_role_lines.get("unknown", "")
        )
        body = self.examiner_role_body.format(
            max_words=max_words,
            common_rules=self.common_safety_and_level_rules,
        )
        return role_template.format(name=name) + body

    def format_partner_system_prompt(
        self, *, gender: str, name: str, max_words: int
    ) -> str:
        """Build partner system prompt matching assigned gender and name."""
        intro_template = self.partner_intro_lines.get(
            gender, self.partner_intro_lines.get("unknown", "")
        )
        body = self.partner_role_body.format(
            max_words=max_words,
            common_rules=self.common_safety_and_level_rules,
        )
        return intro_template.format(name=name) + body

    def format_examiner_intro(self, *, gender: str, name: str) -> str:
        """Format examiner intro label consistent with assigned voice gender."""
        template = self.examiner_intro_labels.get(
            gender, self.examiner_intro_labels.get("unknown", "{name}")
        )
        return template.format(name=name)


class ExamProfile(BaseModel):
    """Complete data-driven configuration for one language/exam/level profile."""

    id: str = Field(min_length=1)
    available: bool = True
    language_code: str = Field(min_length=2)
    language_name: str = Field(min_length=1)
    exam_code: str = Field(min_length=1)
    exam_name: str = Field(min_length=1)
    level_code: str = Field(min_length=1)
    level_name: str = Field(min_length=1)
    provider_name: str = ""
    display_name: str = Field(min_length=1)
    suite_title: str = Field(min_length=1)
    short_label: str = Field(min_length=1)
    non_affiliation_notice: str = Field(min_length=1)
    disclaimer_text: str = ""
    content_dir: str = "."
    card_bank_path: str = Field(min_length=1)
    simulations_dir: str = "simulations"
    prompt_pack: str = "prompts.json"
    locale: ProfileLocaleConfig
    voices: ProfileVoicePersonas
    language_limits: ProfileLanguageLimits
    scoring: ProfileScoringRules
    mock_exam: MockExamStructure = Field(default_factory=MockExamStructure)
    modules: dict[str, ProfileModuleSpec]

    _profile_dir: Path | None = None
    _loaded_prompts: ProfilePromptPack | None = None

    def model_post_init(self, __context: Any) -> None:
        # Ensure each module spec knows its own ID and fallback display name.
        for key, spec in self.modules.items():
            if not spec.id:
                spec.id = key
            resolved_name = spec.resolved_display_name()
            if not spec.display_name:
                spec.display_name = resolved_name
            if not spec.label:
                spec.label = resolved_name
        if not self.mock_exam.module_order:
            self.mock_exam.module_order = [
                k for k, v in self.modules.items() if v.enabled
            ]
        if not self.disclaimer_text:
            self.disclaimer_text = self.non_affiliation_notice

    def set_runtime_context(
        self, *, profile_dir: Path, prompts_pack: ProfilePromptPack
    ) -> "ExamProfile":
        """Attach resolved directory and loaded prompt pack after validation."""
        object.__setattr__(self, "_profile_dir", profile_dir)
        object.__setattr__(self, "_loaded_prompts", prompts_pack)
        return self

    @property
    def profile_dir(self) -> Path:
        """Absolute directory containing this profile's JSON and content files."""
        if self._profile_dir is None:
            raise RuntimeError(f"Profile '{self.id}' has no resolved profile_dir.")
        return self._profile_dir

    @property
    def prompts(self) -> ProfilePromptPack:
        """Loaded ProfilePromptPack bound to this exam profile."""
        if self._loaded_prompts is None:
            raise RuntimeError(f"Profile '{self.id}' has no loaded prompt pack.")
        return self._loaded_prompts

    def resolve_content_dir(self) -> Path:
        """Return absolute directory holding module set subdirectories."""
        candidate = Path(self.content_dir)
        if candidate.is_absolute():
            return candidate
        return (self.profile_dir / candidate).resolve()

    def resolve_card_bank_path(self) -> Path:
        """Return absolute path to the profile's speaking card bank JSON."""
        candidate = Path(self.card_bank_path)
        if candidate.is_absolute():
            return candidate
        return (self.profile_dir / candidate).resolve()

    def resolve_simulations_dir(self) -> Path:
        """Return absolute directory for simulation scenario JSON files."""
        candidate = Path(self.simulations_dir)
        if candidate.is_absolute():
            return candidate
        return (self.profile_dir / candidate).resolve()

    def resolve_voices_config_path(self) -> Path:
        """Return absolute path to the per-language voice metadata JSON."""
        candidate = Path(self.voices.config_path)
        if candidate.is_absolute():
            return candidate
        return resolve_repo_path(self.voices.config_path)

    def expected_items_for(self, module: str) -> int:
        """Return expected servable item count for a module."""
        spec = self.modules.get(module)
        if spec is None:
            raise KeyError(
                f"Module '{module}' is not configured in profile '{self.id}'."
            )
        return spec.expected_items

    def timer_minutes_for(self, module: str) -> int:
        """Return exam-mode timer length in minutes for a module."""
        spec = self.modules.get(module)
        if spec is None:
            raise KeyError(
                f"Module '{module}' is not configured in profile '{self.id}'."
            )
        return spec.timer_minutes

    def module_max_raw(self, module: str) -> float:
        """Return maximum raw points for a module."""
        spec = self.modules.get(module)
        if spec is None:
            return 20.0
        return spec.max_raw

    def module_max_scaled(self, module: str) -> float:
        """Return maximum scaled points for a module."""
        spec = self.modules.get(module)
        if spec is None:
            return self.scoring.module_max_scaled
        return spec.max_scaled

    def to_public_dict(self) -> dict[str, Any]:
        """Serialize safe profile metadata for API clients (no prompt templates or server paths)."""
        return {
            "id": self.id,
            "available": self.available,
            "language_code": self.language_code,
            "language_name": self.language_name,
            "exam_code": self.exam_code,
            "exam_name": self.exam_name,
            "level_code": self.level_code,
            "level_name": self.level_name,
            "provider_name": self.provider_name,
            "display_name": self.display_name,
            "suite_title": self.suite_title,
            "short_label": self.short_label,
            "non_affiliation_notice": self.non_affiliation_notice,
            "disclaimer_text": self.disclaimer_text or self.non_affiliation_notice,
            "locale": {
                "speech_recognition_lang": self.locale.speech_recognition_lang,
                "tts_voice_lang": self.locale.tts_voice_lang,
            },
            "scoring": self.scoring.model_dump(),
            "mock_exam": self.mock_exam.model_dump(),
            "modules": {
                name: spec.model_dump() for name, spec in self.modules.items()
            },
        }


def _safe_profile_id(profile_id: str) -> bool:
    return (
        bool(profile_id)
        and "/" not in profile_id
        and "\\" not in profile_id
        and ".." not in profile_id
    )


def load_catalog(settings: Settings) -> CatalogFile:
    """Load and validate catalog.json from settings.catalog_path."""
    catalog_path = resolve_repo_path(settings.catalog_path)
    if not catalog_path.is_file():
        raise FileNotFoundError(f"Catalog file not found: {catalog_path}")
    raw = json.loads(catalog_path.read_text(encoding="utf-8"))
    return CatalogFile.model_validate(raw)


def load_profile(
    profile_id: str,
    settings: Settings,
    *,
    require_available: bool = False,
) -> ExamProfile:
    """Load one ExamProfile and its prompt pack from settings.profiles_dir."""
    clean_id = profile_id.strip()
    if not _safe_profile_id(clean_id):
        raise ValueError(f"Invalid profile ID: {profile_id!r}")

    profiles_root = resolve_repo_path(settings.profiles_dir)
    profile_dir = (profiles_root / clean_id).resolve()
    try:
        profile_dir.relative_to(profiles_root.resolve())
    except ValueError as exc:
        raise ValueError(f"Profile ID escapes profiles_dir: {profile_id!r}") from exc

    profile_path = profile_dir / "profile.json"
    if not profile_path.is_file():
        raise FileNotFoundError(f"Exam profile not found: '{clean_id}'")

    raw_profile = json.loads(profile_path.read_text(encoding="utf-8"))
    profile = ExamProfile.model_validate(raw_profile)
    if profile.id != clean_id:
        raise ValueError(
            f"Profile ID mismatch: folder '{clean_id}' contains id '{profile.id}'."
        )
    if require_available and not profile.available:
        raise PermissionError(f"Exam profile '{clean_id}' is not available yet.")

    prompt_path = (profile_dir / profile.prompt_pack).resolve()
    try:
        prompt_path.relative_to(profile_dir)
    except ValueError as exc:
        raise ValueError(
            f"Prompt pack path escapes profile dir: {profile.prompt_pack!r}"
        ) from exc
    if not prompt_path.is_file():
        raise FileNotFoundError(
            f"Prompt pack '{profile.prompt_pack}' missing for profile '{clean_id}'."
        )

    raw_prompts = json.loads(prompt_path.read_text(encoding="utf-8"))
    prompts_pack = ProfilePromptPack.model_validate(raw_prompts)
    return profile.set_runtime_context(
        profile_dir=profile_dir, prompts_pack=prompts_pack
    )


def load_available_profiles(settings: Settings) -> dict[str, ExamProfile]:
    """Load every available profile referenced by catalog.json."""
    catalog = load_catalog(settings)
    loaded: dict[str, ExamProfile] = {}
    for pid in catalog.available_profile_ids():
        loaded[pid] = load_profile(pid, settings, require_available=True)
    if not loaded:
        raise RuntimeError("Catalog defines no available exam profiles.")
    return loaded


def get_default_profile(settings: Settings) -> ExamProfile:
    """Load the configured default exam profile."""
    return load_profile(settings.default_profile_id, settings, require_available=False)


def build_legacy_profile_from_settings(
    settings: Settings,
    *,
    content_dir_override: str | None = None,
) -> ExamProfile:
    """Build an ExamProfile using de-goethe-a2 defaults while respecting Settings overrides."""
    base = _cached_default_profile_from_disk(
        str(resolve_repo_path(settings.profiles_dir)),
        settings.default_profile_id,
    )
    resolved_content = (
        str(resolve_repo_path(content_dir_override))
        if content_dir_override is not None
        else str(base.resolve_content_dir())
    )
    updated_limits = base.language_limits.model_copy(
        update={
            "max_avg_sentence_words": settings.a2_max_avg_sentence_words,
            "max_sentence_words": settings.a2_max_sentence_words,
            "max_words_per_bot_turn": settings.max_words_per_bot_turn,
            "max_words_per_bot_sentence": settings.max_words_per_bot_sentence,
            "banned_patterns": list(settings.a2_banned_patterns),
        }
    )
    updated_scoring = base.scoring.model_copy(
        update={
            "scale_factor": settings.score_scale_factor,
            "pass_total": settings.pass_total,
            "pass_written_min": settings.pass_written_min,
            "pass_oral_min": settings.pass_oral_min,
            "sprechen_score_formula": settings.sprechen_score_formula,
        }
    )
    updated = base.model_copy(
        update={
            "content_dir": resolved_content,
            "language_limits": updated_limits,
            "scoring": updated_scoring,
        }
    )
    return updated.set_runtime_context(
        profile_dir=base.profile_dir,
        prompts_pack=base.prompts,
    )


@lru_cache(maxsize=8)
def _cached_default_profile_from_disk(
    profiles_dir_str: str, default_profile_id: str
) -> ExamProfile:
    temp_settings = Settings(
        profiles_dir=profiles_dir_str,
        default_profile_id=default_profile_id,
    )
    return load_profile(default_profile_id, temp_settings)


def clear_profile_cache() -> None:
    """Clear cached profile lookups (useful in tests)."""
    _cached_default_profile_from_disk.cache_clear()
