"""End-of-exam feedback report schema, strict LLM JSON parsing, and retry logic."""

import json
import logging
import re
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, Field, ValidationError

from app import prompts
from app.config import Settings
from app.exam import ExamSession
from app.providers.base import ChatMessage, LLMProvider, ProviderError

if TYPE_CHECKING:
    from app.profiles import ExamProfile

logger = logging.getLogger("rumzhi.report")

PRACTICE_DISCLAIMER = (
    "Practice estimate, not an official result. "
    "Rumzhi is not affiliated with the Goethe-Institut or telc."
)
PRONUNCIATION_NOT_ASSESSED = "Not assessed in this version"
LOW_TALK_SHARE_NOTE = (
    "Your speaking share fell below the target threshold in at least one part. "
    "In the real exam, contributing too little can lead to zero task-fulfilment points."
)

_CODE_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)
_NON_SPOKEN_CHARS_RE = re.compile(r"[^a-zäöüß0-9]")


def _normalize_spoken(text: str) -> str:
    """Strip case, whitespace, and punctuation to compare spoken form only."""
    return _NON_SPOKEN_CHARS_RE.sub("", text.lower())


def filter_spoken_mistakes(mistakes: list["MistakeItem"]) -> list["MistakeItem"]:
    """Drop non-spoken STT artifact corrections (only punctuation, case, or word spacing)."""
    return [
        item
        for item in mistakes
        if _normalize_spoken(item.mistake) != _normalize_spoken(item.correction)
    ]


class RubricScore(BaseModel):
    """Strict LLM schema for one assessed rubric criterion (1 to 5)."""

    score: int = Field(ge=1, le=5)
    reason: str = Field(min_length=1, max_length=240)
    examples: list[str] = Field(min_length=1, max_length=2)


class MistakeItem(BaseModel):
    """Single learner mistake with correction and brief explanation."""

    mistake: str = Field(min_length=1, max_length=200)
    correction: str = Field(min_length=1, max_length=200)
    note: str = Field(min_length=1, max_length=200)


class LLMReportPayload(BaseModel):
    """Strict JSON schema expected from the LLM for end-of-exam evaluation."""

    task_fulfilment: RubricScore
    language: RubricScore
    mistakes: list[MistakeItem] = Field(max_length=3)
    phrases_to_practise: list[str] = Field(min_length=5, max_length=5)


class RubricDisplay(BaseModel):
    """Rendered rubric section (allows null score only when LLM generation is unavailable)."""

    score: int | None = Field(default=None, ge=1, le=5)
    reason: str
    examples: list[str]


class PronunciationDisplay(BaseModel):
    """Fixed pronunciation placeholder until audio pronunciation scoring exists."""

    score: None = None
    text: str = PRONUNCIATION_NOT_ASSESSED


class ExamReport(BaseModel):
    """Complete persisted feedback report sent to the frontend."""

    disclaimer: str = PRACTICE_DISCLAIMER
    task_fulfilment: RubricDisplay
    language: RubricDisplay
    pronunciation: PronunciationDisplay = Field(default_factory=PronunciationDisplay)
    mistakes: list[MistakeItem]
    phrases_to_practise: list[str]
    talk_share: dict[str, Any]
    low_talk_share_flagged: bool
    low_talk_share_note: str | None = None
    generated_by_model: str


def strip_json_fences(raw_text: str) -> str:
    """Remove optional markdown code fences around a JSON response."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = _CODE_FENCE_RE.sub("", cleaned).strip()
    return cleaned


def _format_transcript_for_prompt(turns: list[tuple[str, str, str]]) -> str:
    if not turns:
        return "(No spoken turns recorded.)"
    lines = [f"[{part}] {speaker}: {text}" for part, speaker, text in turns]
    return "\n".join(lines[-40:])


async def generate_report(
    *,
    session: ExamSession,
    turns: list[tuple[str, str, str]],
    llm: LLMProvider,
    settings: Settings,
    profile: "ExamProfile | None" = None,
) -> ExamReport:
    """Generate and validate an ExamReport, retrying once on invalid JSON."""
    active_profile = profile or session.profile
    pack = active_profile.prompts if active_profile is not None else None
    disclaimer = (
        active_profile.non_affiliation_notice
        if active_profile is not None
        else PRACTICE_DISCLAIMER
    )
    fallback_phrases = (
        list(pack.fallback_phrases)
        if pack is not None
        else [
            "Wie heißt du und woher kommst du? (What is your name and where are you from?)",
            "Ich komme aus ... und lerne hier Deutsch. (I come from ... and learn German here.)",
            "Können wir uns am Freitag um 15 Uhr treffen? (Can we meet on Friday at 3 pm?)",
            "Tut mir leid, da habe ich leider keine Zeit. (Sorry, I do not have time then.)",
            "Das ist eine gute Idee, einverstanden! (That is a good idea, agreed!)",
        ]
    )

    talk_share = session.talk_share.summary(settings.min_user_talk_share)
    low_flagged = any(
        bool(part_stats.get("low_talk_share"))
        for part_stats in talk_share.get("parts", {}).values()
    )
    low_note = LOW_TALK_SHARE_NOTE if low_flagged else None

    has_user_speech = any(speaker == "user" for _, speaker, _ in turns)
    if not has_user_speech:
        return _build_fallback_report(
            talk_share=talk_share,
            low_flagged=low_flagged,
            low_note=low_note,
            reason="Not enough candidate speech was recorded to estimate rubric scores.",
            model="fallback",
            disclaimer=disclaimer,
            fallback_phrases=fallback_phrases,
        )

    sys_prompt = pack.report_system_prompt if pack else prompts.REPORT_SYSTEM_PROMPT
    user_tpl = pack.report_user_prompt if pack else prompts.REPORT_USER_PROMPT
    retry_tpl = pack.report_retry_prompt if pack else prompts.REPORT_RETRY_PROMPT
    messages = [
        ChatMessage(role="system", content=sys_prompt),
        ChatMessage(
            role="user",
            content=user_tpl.format(
                display_name=session.display_name,
                talk_share_json=json.dumps(talk_share, ensure_ascii=False),
                transcript_text=_format_transcript_for_prompt(turns),
            ),
        ),
    ]

    last_error = "invalid JSON"
    last_raw = ""
    model_used = "fallback"

    for attempt in range(2):
        call_messages = list(messages)
        if attempt == 1:
            if last_raw:
                call_messages.append(ChatMessage(role="assistant", content=last_raw))
            call_messages.append(
                ChatMessage(
                    role="user",
                    content=retry_tpl.format(error=last_error),
                )
            )

        try:
            response = await llm.generate(
                call_messages,
                max_tokens=settings.report_max_tokens,
                temperature=settings.report_temperature,
                json_mode=True,
                raise_on_failure=True,
            )
        except ProviderError as exc:
            last_error = str(exc)
            logger.warning("Report LLM call failed (attempt=%d): %s", attempt + 1, exc)
            continue

        model_used = response.model
        last_raw = strip_json_fences(response.text)
        try:
            parsed = LLMReportPayload.model_validate_json(last_raw)
            return ExamReport(
                disclaimer=disclaimer,
                task_fulfilment=RubricDisplay(**parsed.task_fulfilment.model_dump()),
                language=RubricDisplay(**parsed.language.model_dump()),
                mistakes=filter_spoken_mistakes(parsed.mistakes),
                phrases_to_practise=parsed.phrases_to_practise,
                talk_share=talk_share,
                low_talk_share_flagged=low_flagged,
                low_talk_share_note=low_note,
                generated_by_model=model_used,
            )
        except ValidationError as exc:
            last_error = exc.errors()[0].get("msg", "validation failed")
            logger.warning(
                "Report JSON failed Pydantic validation (attempt=%d, model=%s): %s",
                attempt + 1,
                model_used,
                last_error,
            )

    return _build_fallback_report(
        talk_share=talk_share,
        low_flagged=low_flagged,
        low_note=low_note,
        reason="Automatic rubric scoring was temporarily unavailable; review your talk share and transcript.",
        model="fallback",
        disclaimer=disclaimer,
        fallback_phrases=fallback_phrases,
    )


def _build_fallback_report(
    *,
    talk_share: dict[str, Any],
    low_flagged: bool,
    low_note: str | None,
    reason: str,
    model: str,
    disclaimer: str = PRACTICE_DISCLAIMER,
    fallback_phrases: list[str] | None = None,
) -> ExamReport:
    return ExamReport(
        disclaimer=disclaimer,
        task_fulfilment=RubricDisplay(score=None, reason=reason, examples=[]),
        language=RubricDisplay(score=None, reason=reason, examples=[]),
        mistakes=[],
        phrases_to_practise=fallback_phrases
        or [
            "Wie heißt du und woher kommst du? (What is your name and where are you from?)",
            "Ich komme aus ... und lerne hier Deutsch. (I come from ... and learn German here.)",
            "Können wir uns am Freitag um 15 Uhr treffen? (Can we meet on Friday at 3 pm?)",
            "Tut mir leid, da habe ich leider keine Zeit. (Sorry, I do not have time then.)",
            "Das ist eine gute Idee, einverstanden! (That is a good idea, agreed!)",
        ],
        talk_share=talk_share,
        low_talk_share_flagged=low_flagged,
        low_talk_share_note=low_note,
        generated_by_model=model,
    )
