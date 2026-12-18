"""Attempt lifecycle, deterministic Lesen scoring, and mistake-bank recording."""

import json
import random
from collections import Counter
from typing import Any, Literal
from uuid import uuid4

from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.content_bank import (
    LesenSet,
    LesenTeil4,
    ModuleName,
    list_modules_summary,
    load_module_set,
    to_public_payload,
)
from app.db import AttemptRow, MistakeRow, utc_now

AttemptMode = Literal["practice", "exam", "mock"]


def _normalize_lesen_answer(teil: int, raw: str) -> str:
    cleaned = raw.strip()
    if not cleaned:
        return ""
    if teil == 4 and cleaned.lower() == "x":
        return "X"
    return cleaned.lower()


def score_lesen(
    lesen_set: LesenSet,
    answers: dict[str, str],
    *,
    scale_factor: float = 1.25,
) -> dict[str, Any]:
    """Deterministically score a LesenSet (1 point/item, Teil 4 ads usable at most once)."""
    reused_teil4_ads: set[str] = set()
    for teil in lesen_set.teile:
        if isinstance(teil, LesenTeil4):
            counts = Counter(
                _normalize_lesen_answer(4, answers.get(item.id, ""))
                for item in teil.items
            )
            reused_teil4_ads = {
                letter
                for letter, cnt in counts.items()
                if letter and letter != "X" and cnt > 1
            }

    item_results: list[dict[str, Any]] = []
    raw_points = 0
    total_items = 0

    for teil in lesen_set.teile:
        for item in teil.items:
            total_items += 1
            raw_user = str(answers.get(item.id, "") or "").strip()
            norm_user = _normalize_lesen_answer(item.teil, raw_user)

            if not norm_user:
                correct = False
                flag: str | None = "unanswered"
            elif item.teil == 4 and norm_user != "X" and norm_user in reused_teil4_ads:
                correct = False
                flag = "double_used_ad"
            elif norm_user == item.answer_key:
                correct = True
                flag = None
                raw_points += 1
            else:
                correct = False
                flag = "wrong"

            item_results.append(
                {
                    "item_id": item.id,
                    "teil": item.teil,
                    "user_answer": raw_user,
                    "correct_answer": item.answer_key,
                    "correct": correct,
                    "rationale": item.rationale,
                    "flag": flag,
                }
            )

    scaled_score = round(raw_points * scale_factor, 2)
    max_scaled = round(total_items * scale_factor, 2)
    return {
        "raw_score": float(raw_points),
        "max_raw": total_items,
        "scaled_score": scaled_score,
        "max_scaled": max_scaled,
        "items": item_results,
    }


def _timer_minutes_for(module: ModuleName, mode: AttemptMode, settings: Settings) -> int | None:
    if mode == "practice":
        return None
    if module == "lesen":
        return settings.exam_timer_lesen_min
    if module == "hoeren":
        return settings.exam_timer_hoeren_min
    return settings.exam_timer_schreiben_min


def start_attempt(
    db_factory: sessionmaker[Session],
    settings: Settings,
    *,
    display_name: str,
    module: ModuleName,
    set_id: str | None,
    mode: AttemptMode,
) -> dict[str, Any]:
    """Create a new in-progress attempt and return its key-free question payload."""
    chosen_set_id = set_id
    if not chosen_set_id:
        available = list_modules_summary(settings).get(module, [])
        if not available:
            raise FileNotFoundError(f"No available sets for module '{module}'.")
        complete_sets = [s for s in available if s["complete"]]
        pool = complete_sets or available
        chosen_set_id = str(random.choice(pool)["set_id"])

    loaded = load_module_set(module, chosen_set_id, settings)
    attempt_id = str(uuid4())
    now = utc_now()

    with db_factory() as db:
        db.add(
            AttemptRow(
                id=attempt_id,
                user_display_name=display_name,
                module=module,
                set_id=chosen_set_id,
                mode=mode,
                started_at=now,
                finished_at=None,
                raw_score=None,
                scaled_score=None,
                answers_json="{}",
                voice_assignment_json=None,
                status="in_progress",
            )
        )
        db.commit()

    return {
        "attempt_id": attempt_id,
        "module": module,
        "set_id": chosen_set_id,
        "mode": mode,
        "status": "in_progress",
        "started_at": now.isoformat(),
        "timer_minutes": _timer_minutes_for(module, mode, settings),
        "answers": {},
        "payload": to_public_payload(loaded),
    }


def get_attempt(
    db_factory: sessionmaker[Session],
    settings: Settings,
    *,
    attempt_id: str,
    display_name: str,
) -> dict[str, Any] | None:
    """Load an existing attempt for resume or result display, owned by display_name."""
    with db_factory() as db:
        row = db.get(AttemptRow, attempt_id)
        if row is None or row.user_display_name != display_name:
            return None

    module: ModuleName = row.module  # type: ignore[assignment]
    mode: AttemptMode = row.mode  # type: ignore[assignment]
    loaded = load_module_set(module, row.set_id, settings)
    answers = json.loads(row.answers_json or "{}")
    timer_minutes = _timer_minutes_for(module, mode, settings)

    remaining_seconds: int | None = None
    if timer_minutes is not None and row.status == "in_progress":
        elapsed = (utc_now() - row.started_at).total_seconds()
        remaining_seconds = max(0, int(timer_minutes * 60 - elapsed))

    response: dict[str, Any] = {
        "attempt_id": row.id,
        "module": module,
        "set_id": row.set_id,
        "mode": mode,
        "status": row.status,
        "started_at": row.started_at.isoformat(),
        "finished_at": row.finished_at.isoformat() if row.finished_at else None,
        "timer_minutes": timer_minutes,
        "remaining_seconds": remaining_seconds,
        "answers": answers,
        "payload": to_public_payload(loaded),
    }
    if row.status == "submitted" and isinstance(loaded, LesenSet):
        response["result"] = _format_submitted_result(
            loaded, answers, row, mode, settings
        )
    return response


def save_attempt_answers(
    db_factory: sessionmaker[Session],
    *,
    attempt_id: str,
    display_name: str,
    answers: dict[str, str],
) -> dict[str, Any] | None:
    """Autosave answers on an in-progress attempt."""
    with db_factory() as db:
        row = db.get(AttemptRow, attempt_id)
        if row is None or row.user_display_name != display_name:
            return None
        if row.status != "in_progress":
            raise ValueError("Attempt has already been submitted.")
        cleaned = {str(k): str(v) for k, v in answers.items()}
        row.answers_json = json.dumps(cleaned, ensure_ascii=False)
        db.commit()
    return {"attempt_id": attempt_id, "saved_count": len(cleaned)}


def submit_attempt(
    db_factory: sessionmaker[Session],
    settings: Settings,
    *,
    attempt_id: str,
    display_name: str,
    answers: dict[str, str] | None = None,
) -> dict[str, Any] | None:
    """Score and finalize an attempt, recording wrong answers into the mistake bank."""
    with db_factory() as db:
        row = db.get(AttemptRow, attempt_id)
        if row is None or row.user_display_name != display_name:
            return None

        module: ModuleName = row.module  # type: ignore[assignment]
        mode: AttemptMode = row.mode  # type: ignore[assignment]
        loaded = load_module_set(module, row.set_id, settings)

        if not isinstance(loaded, LesenSet):
            raise NotImplementedError(
                f"Submission for module '{module}' arrives in a later milestone."
            )

        current_answers = json.loads(row.answers_json or "{}")
        if row.status == "submitted":
            return _format_submitted_result(
                loaded, current_answers, row, mode, settings
            )

        if answers is not None:
            current_answers = {str(k): str(v) for k, v in answers.items()}
            row.answers_json = json.dumps(current_answers, ensure_ascii=False)

        scored = score_lesen(
            loaded, current_answers, scale_factor=settings.score_scale_factor
        )
        now = utc_now()
        row.raw_score = scored["raw_score"]
        row.scaled_score = scored["scaled_score"]
        row.finished_at = now
        row.status = "submitted"

        for item_res in scored["items"]:
            if not item_res["correct"]:
                db.add(
                    MistakeRow(
                        user_display_name=display_name,
                        module=module,
                        item_id=item_res["item_id"],
                        user_answer=item_res["user_answer"] or "(unanswered)",
                        correct_answer=item_res["correct_answer"],
                        rationale=item_res["rationale"],
                        created_at=now,
                        reviewed_at=None,
                    )
                )
        db.commit()

    return _format_submitted_result(loaded, current_answers, row, mode, settings)


def _format_submitted_result(
    loaded: LesenSet,
    answers: dict[str, str],
    row: AttemptRow,
    mode: AttemptMode,
    settings: Settings,
) -> dict[str, Any]:
    scored = score_lesen(loaded, answers, scale_factor=settings.score_scale_factor)
    base: dict[str, Any] = {
        "attempt_id": row.id,
        "module": row.module,
        "set_id": row.set_id,
        "mode": mode,
        "raw_score": scored["raw_score"],
        "max_raw": scored["max_raw"],
        "scaled_score": scored["scaled_score"],
        "max_scaled": scored["max_scaled"],
        "disclaimer": (
            "Practice estimate, not an official result. "
            "SprechPath is not affiliated with the Goethe-Institut or telc."
        ),
        "feedback_hidden": mode != "practice",
    }
    if mode == "practice":
        base["items"] = scored["items"]
    else:
        base["items"] = []
    return base
