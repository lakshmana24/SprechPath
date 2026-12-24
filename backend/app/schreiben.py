"""Deterministic checks and strict LLM evaluation for Goethe A2 Schreiben tasks."""

import json
import logging
import re
from typing import TYPE_CHECKING, Any, Literal

from pydantic import BaseModel, Field, ValidationError

from app import prompts
from app.config import Settings
from app.content_bank import SchreibenTask
from app.providers.base import ChatMessage, LLMProvider, ProviderError
from app.report import strip_json_fences

if TYPE_CHECKING:
    from app.profiles import ExamProfile

logger = logging.getLogger("rumzhi.schreiben")

_GREETING_RE = re.compile(
    r"(?im)(?:^|\n)\s*(?:hallo|hi|hey|liebe[rnms]?|guten\s+(?:tag|morgen|abend)|sehr\s+geehrte[rn]?)\b"
)
_CLOSING_RE = re.compile(
    r"(?im)(?:lg|viele\s+grüße|liebe\s+grüße|mit\s+freundlichen\s+grüßen|"
    r"bis\s+(?:bald|dann|morgen|später|gleich)|danke(?:\s+dir|\s+ihnen)?|schöne\s+grüße|tschüss|alles\s+gute)\b"
)
_DU_REGISTER_RE = re.compile(
    r"(?i)\b(?:du|dir|dich|dein|deine|deinen|deiner|deinem|deines|hast|bist|kannst|möchtest|kommst|"
    r"entschuldige|schreib|komm|sag|lg|liebe\s+grüße|tschüss|bis\s+(?:bald|gleich|später|morgen)|hi|hey)\b"
)
# Formal pronouns Sie/Ihnen/Ihr* are capitalized in German (case-sensitive avoids 'sie'=she/they).
_SIE_PRONOUN_RE = re.compile(r"\b(?:Sie|Ihnen|Ihr|Ihre|Ihren|Ihrer|Ihrem|Ihres)\b")
_SIE_FORMULA_RE = re.compile(
    r"(?i)\b(?:sehr\s+geehrte|mit\s+freundlichen\s+grüßen)\b"
)


class ContentPointVerdict(BaseModel):
    """Coverage verdict for one of the 3 required content points."""

    point: str = Field(min_length=1, max_length=240)
    covered: bool
    quote: str = Field(default="", max_length=200)


class CriterionScore(BaseModel):
    """Single Goethe A2 writing criterion score (0.0 to 2.5 raw points)."""

    grade: Literal["A", "B", "C", "D", "E"]
    score: float = Field(ge=0.0, le=2.5)
    reason: str = Field(min_length=1, max_length=240)


class SchreibenCriteria(BaseModel):
    """Four A2 writing criteria summing to 10.0 raw points per task."""

    task_fulfilment: CriterionScore
    coherence: CriterionScore
    vocabulary: CriterionScore
    structures: CriterionScore


class SchreibenCorrection(BaseModel):
    """Single grammar/vocabulary correction with bilingual DE/EN explanation."""

    original: str = Field(min_length=1, max_length=200)
    correction: str = Field(min_length=1, max_length=200)
    explanation_de: str = Field(min_length=1, max_length=240)
    explanation_en: str = Field(min_length=1, max_length=240)


class SchreibenLLMPayload(BaseModel):
    """Strict JSON schema expected from the LLM for one Schreiben task."""

    content_points: list[ContentPointVerdict] = Field(min_length=3, max_length=3)
    criteria: SchreibenCriteria
    corrections: list[SchreibenCorrection] = Field(default_factory=list, max_length=3)


def count_words(text: str) -> int:
    """Count whitespace-separated tokens identically to frontend live counter."""
    return len([part for part in text.strip().split() if part])


def run_deterministic_checks(text: str, task: SchreibenTask) -> dict[str, Any]:
    """Run deterministic word-count, greeting/closing, and du/Sie register checks."""
    clean = text.strip()
    words = count_words(clean)
    half_min = task.word_min // 2

    if words == 0:
        word_status = "empty"
    elif words < half_min:
        word_status = "under_50_percent"
    elif words < task.word_min:
        word_status = "too_short"
    elif words > task.word_max:
        word_status = "over_limit"
    else:
        word_status = "within_range"

    has_greeting = bool(_GREETING_RE.search(clean))
    has_closing = bool(_CLOSING_RE.search(clean))

    has_du = bool(_DU_REGISTER_RE.search(clean))
    has_sie = bool(_SIE_PRONOUN_RE.search(clean) or _SIE_FORMULA_RE.search(clean))

    if has_du and has_sie:
        detected_register = "mixed"
        register_ok = False
        register_note = f"Mixed informal (du) and formal (Sie); expected '{task.address_register}'."
    elif has_du:
        detected_register = "du"
        register_ok = task.address_register == "du"
        register_note = (
            "Matches informal 'du' register."
            if register_ok
            else "Used informal 'du' instead of formal 'Sie'."
        )
    elif has_sie:
        detected_register = "Sie"
        register_ok = task.address_register == "Sie"
        register_note = (
            "Matches formal 'Sie' register."
            if register_ok
            else "Used formal 'Sie' instead of informal 'du'."
        )
    else:
        detected_register = "unclear"
        register_ok = False
        register_note = f"No clear '{task.address_register}' address markers detected."

    return {
        "word_count": words,
        "word_min": task.word_min,
        "word_max": task.word_max,
        "word_status": word_status,
        "under_50_percent": words < half_min,
        "has_greeting": has_greeting,
        "has_closing": has_closing,
        "expected_register": task.address_register,
        "detected_register": detected_register,
        "register_ok": register_ok,
        "register_note": register_note,
    }


def _fallback_evaluation(
    *,
    task: SchreibenTask,
    deterministic: dict[str, Any],
    reason: str,
) -> dict[str, Any]:
    """Build deterministic-only evaluation when text is empty or LLM is unavailable."""
    is_zero = deterministic["word_count"] == 0 or deterministic["under_50_percent"]
    if is_zero:
        base_grade: Literal["A", "B", "C", "D", "E"] = "E"
        base_score = 0.0
    elif deterministic["register_ok"] and deterministic["has_greeting"] and deterministic["has_closing"]:
        base_grade = "B"
        base_score = 1.75
    else:
        base_grade = "C"
        base_score = 1.0

    raw_total = 0.0 if is_zero else round(base_score * 4, 2)
    return {
        "task_id": task.id,
        "teil": task.teil,
        "raw_score": raw_total,
        "max_raw": 10.0,
        "deterministic": deterministic,
        "grade_e_zeroed": is_zero,
        "content_points": [
            {
                "point": pt,
                "covered": False,
                "quote": "",
            }
            for pt in task.content_points
        ],
        "criteria": {
            key: {
                "grade": base_grade,
                "score": 0.0 if is_zero else base_score,
                "reason": reason,
            }
            for key in ("task_fulfilment", "coherence", "vocabulary", "structures")
        },
        "corrections": [],
        "generated_by_model": "fallback",
    }


async def evaluate_schreiben_task(
    *,
    task: SchreibenTask,
    learner_text: str,
    llm: LLMProvider,
    settings: Settings,
    profile: "ExamProfile | None" = None,
) -> dict[str, Any]:
    """Evaluate one Schreiben task: deterministic checks first, then 1 strict-JSON LLM call."""
    deterministic = run_deterministic_checks(learner_text, task)
    clean_text = learner_text.strip()
    if not clean_text:
        return _fallback_evaluation(
            task=task,
            deterministic=deterministic,
            reason="No text was submitted for this task.",
        )

    pack = profile.prompts if profile is not None else None
    sys_prompt = (
        pack.schreiben_eval_system_prompt
        if pack
        else prompts.SCHREIBEN_EVAL_SYSTEM_PROMPT
    )
    user_tpl = (
        pack.schreiben_eval_user_prompt
        if pack
        else prompts.SCHREIBEN_EVAL_USER_PROMPT
    )
    retry_tpl = (
        pack.schreiben_eval_retry_prompt
        if pack
        else prompts.SCHREIBEN_EVAL_RETRY_PROMPT
    )
    safe_user_prompt = user_tpl.format(
        task_type=task.task_type,
        teil=task.teil,
        register=task.address_register,
        word_min=task.word_min,
        word_max=task.word_max,
        situation=task.situation,
        point_1=task.content_points[0],
        point_2=task.content_points[1],
        point_3=task.content_points[2],
        word_count=deterministic["word_count"],
        word_status=deterministic["word_status"],
        has_greeting=deterministic["has_greeting"],
        has_closing=deterministic["has_closing"],
        register_status="ok" if deterministic["register_ok"] else deterministic["detected_register"],
        register_note=deterministic["register_note"],
        learner_text=clean_text,
    )

    messages = [
        ChatMessage(role="system", content=sys_prompt),
        ChatMessage(role="user", content=safe_user_prompt),
    ]

    parsed: SchreibenLLMPayload | None = None
    model_name = "fallback"
    last_error = ""

    for attempt in range(2):
        try:
            response = await llm.generate(
                messages,
                max_tokens=settings.report_max_tokens,
                temperature=settings.report_temperature,
                json_mode=True,
                raise_on_failure=True,
            )
            model_name = response.model
            cleaned = strip_json_fences(response.text)
            parsed = SchreibenLLMPayload.model_validate_json(cleaned)
            break
        except ProviderError as exc:
            logger.warning("Schreiben LLM evaluation failed (%s): %s", task.id, exc)
            return _fallback_evaluation(
                task=task,
                deterministic=deterministic,
                reason="AI feedback service was temporarily unavailable; provisional estimate only.",
            )
        except (ValidationError, json.JSONDecodeError) as exc:
            last_error = str(exc)
            logger.info(
                "Invalid JSON from Schreiben LLM on attempt %d (%s): %s",
                attempt + 1,
                task.id,
                last_error[:160],
            )
            if attempt == 0:
                messages = [
                    *messages,
                    ChatMessage(role="assistant", content=response.text),
                    ChatMessage(
                        role="user",
                        content=retry_tpl.format(
                            error=last_error[:160]
                        ),
                    ),
                ]

    if parsed is None:
        return _fallback_evaluation(
            task=task,
            deterministic=deterministic,
            reason="Could not parse detailed AI rubric output; provisional deterministic estimate.",
        )

    # Normalize & enforce official Grade-E (<50% words or 0 points/E task fulfilment) rule.
    crit_dict: dict[str, dict[str, Any]] = {}
    for key in ("task_fulfilment", "coherence", "vocabulary", "structures"):
        crit_obj: CriterionScore = getattr(parsed.criteria, key)
        norm_score = min(2.5, max(0.0, round(crit_obj.score * 4) / 4))
        crit_dict[key] = {
            "grade": crit_obj.grade,
            "score": norm_score if crit_obj.grade != "E" else 0.0,
            "reason": crit_obj.reason,
        }

    none_covered = all(not cp.covered for cp in parsed.content_points)
    grade_e_zeroed = (
        bool(deterministic["under_50_percent"])
        or crit_dict["task_fulfilment"]["grade"] == "E"
        or none_covered
    )
    if grade_e_zeroed:
        crit_dict["task_fulfilment"]["grade"] = "E"
        crit_dict["task_fulfilment"]["score"] = 0.0
        raw_score = 0.0
    else:
        raw_score = round(sum(float(v["score"]) for v in crit_dict.values()), 2)

    return {
        "task_id": task.id,
        "teil": task.teil,
        "raw_score": raw_score,
        "max_raw": 10.0,
        "deterministic": deterministic,
        "grade_e_zeroed": grade_e_zeroed,
        "content_points": [
            {
                "point": task.content_points[idx],
                "covered": cp.covered,
                "quote": cp.quote,
            }
            for idx, cp in enumerate(parsed.content_points)
        ],
        "criteria": crit_dict,
        "corrections": [c.model_dump() for c in parsed.corrections],
        "generated_by_model": model_name,
    }
