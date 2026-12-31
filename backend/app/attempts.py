"""Attempt lifecycle, deterministic module scoring, and mistake-bank recording."""

from collections import Counter
from datetime import timezone
import json
import random
from typing import TYPE_CHECKING, Any, Literal
from uuid import uuid4

from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.content_bank import (
    HoerenSet,
    HoerenTeil1,
    HoerenTeil2,
    HoerenTeil3,
    HoerenTeil4,
    LesenSet,
    LesenTeil4,
    ModuleName,
    SchreibenSet,
    ScriptTurn,
    list_modules_summary,
    load_module_set,
    to_public_payload,
)
from app.db import AttemptRow, MistakeRow, get_user_set_last_used, utc_now
from app.providers.base import LLMProvider
from app.schreiben import evaluate_schreiben_task
from app.voices import VoiceSpec, assign_hoeren_voices, hoeren_clip_id_for_teil, scan_voice_pool

if TYPE_CHECKING:
    from app.profiles import ExamProfile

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


def score_hoeren(
    hoeren_set: HoerenSet,
    answers: dict[str, str],
    *,
    scale_factor: float = 1.25,
) -> dict[str, Any]:
    """Deterministically score a HoerenSet (1 pt/item; Teil 2 options unique a–i)."""
    reused_teil2_options: set[str] = set()
    for teil in hoeren_set.teile:
        if isinstance(teil, HoerenTeil2):
            counts = Counter(
                str(answers.get(item.id, "") or "").strip().lower()
                for item in teil.items
                if str(answers.get(item.id, "") or "").strip()
            )
            reused_teil2_options = {opt for opt, cnt in counts.items() if cnt > 1}

    item_results: list[dict[str, Any]] = []
    raw_points = 0
    total_items = 0

    for teil in hoeren_set.teile:
        for item in teil.items:
            total_items += 1
            raw_user = str(answers.get(item.id, "") or "").strip()
            norm_user = raw_user.lower()

            if not norm_user:
                correct = False
                flag: str | None = "unanswered"
            elif item.teil == 2 and norm_user in reused_teil2_options:
                correct = False
                flag = "double_used_option"
            elif norm_user == item.answer_key.lower():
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


def _build_hoeren_meta(
    hoeren_set: HoerenSet,
    play_counts: dict[str, int],
    mode: AttemptMode,
    settings: Settings,
) -> dict[str, Any]:
    max_plays_by_clip: dict[str, int | None] = {}
    for teil in hoeren_set.teile:
        if isinstance(teil, HoerenTeil2):
            cid = hoeren_clip_id_for_teil(hoeren_set.set_id, 2, "")
            max_plays_by_clip[cid] = None if mode == "practice" else int(teil.plays)
        elif isinstance(teil, HoerenTeil4):
            cid = hoeren_clip_id_for_teil(hoeren_set.set_id, 4, "")
            max_plays_by_clip[cid] = None if mode == "practice" else int(teil.plays)
        else:
            for item in teil.items:
                cid = hoeren_clip_id_for_teil(hoeren_set.set_id, int(item.teil), item.id)
                max_plays_by_clip[cid] = None if mode == "practice" else int(item.plays)

    return {
        "max_plays_by_clip": max_plays_by_clip,
        "play_counts": {k: int(v) for k, v in play_counts.items()},
        "pause_before_repeat_ms": settings.hoeren_pause_before_repeat_ms,
    }


def _timer_minutes_for(
    module: ModuleName,
    mode: AttemptMode,
    settings: Settings,
    *,
    profile: "ExamProfile | None" = None,
) -> int | None:
    if mode == "practice":
        return None
    if profile is not None and module in profile.modules:
        return profile.timer_minutes_for(module)
    if module == "lesen":
        return settings.exam_timer_lesen_min
    if module == "hoeren":
        return settings.exam_timer_hoeren_min
    return settings.exam_timer_schreiben_min


def _scaled_timer_seconds(timer_minutes: int | None, settings: Settings) -> int | None:
    if timer_minutes is None:
        return None
    scale = max(1.0, float(settings.exam_time_scale))
    return max(1, int(round((timer_minutes * 60) / scale)))


def _scale_factor_for(
    settings: Settings, *, profile: "ExamProfile | None" = None
) -> float:
    return profile.scoring.scale_factor if profile is not None else settings.score_scale_factor


def _disclaimer_for(profile: "ExamProfile | None" = None) -> str:
    if profile is not None:
        return profile.non_affiliation_notice
    return (
        "Practice estimate, not an official result. "
        "Rumzhi is not affiliated with the Goethe-Institut or telc."
    )


def choose_next_set_id(
    available_sets: list[dict[str, Any]],
    last_used: dict[str, Any],
    *,
    rng: random.Random | None = None,
) -> str:
    """Pick a complete set preferring unseen sets first, then least recently used."""
    complete_sets = [s for s in available_sets if s.get("complete")]
    pool = complete_sets or available_sets
    chooser = rng or random.Random()
    unseen = [s for s in pool if s["set_id"] not in last_used]
    if unseen:
        return str(chooser.choice(unseen)["set_id"])
    oldest_ts = min(last_used[s["set_id"]] for s in pool)
    lru_pool = [s for s in pool if last_used[s["set_id"]] == oldest_ts]
    return str(chooser.choice(lru_pool)["set_id"])


def start_attempt(
    db_factory: sessionmaker[Session],
    settings: Settings,
    *,
    display_name: str,
    module: ModuleName,
    set_id: str | None,
    mode: AttemptMode,
    voice_pool: list[VoiceSpec] | None = None,
    profile: "ExamProfile | None" = None,
) -> dict[str, Any]:
    """Create a new in-progress attempt and return its key-free question payload."""
    profile_id = profile.id if profile is not None else settings.default_profile_id
    chosen_set_id = set_id
    if not chosen_set_id:
        available = list_modules_summary(settings, profile=profile).get(module, [])
        if not available:
            raise FileNotFoundError(f"No available sets for module '{module}'.")
        last_used = get_user_set_last_used(
            db_factory,
            display_name=display_name,
            module=module,
            profile_id=profile_id,
        )
        chosen_set_id = choose_next_set_id(available, last_used)

    loaded = load_module_set(module, chosen_set_id, settings, profile=profile)
    attempt_id = str(uuid4())
    now = utc_now()
    voice_assignment_json: str | None = None
    play_counts_json: str | None = None
    if isinstance(loaded, HoerenSet):
        active_voices = (
            voice_pool
            if voice_pool is not None
            else scan_voice_pool(
                settings,
                voices_config_path=(
                    profile.resolve_voices_config_path()
                    if profile is not None
                    else None
                ),
            )
        )
        assignment = assign_hoeren_voices(loaded, active_voices, settings)
        voice_assignment_json = json.dumps(assignment, ensure_ascii=False)
        play_counts_json = "{}"

    with db_factory() as db:
        db.add(
            AttemptRow(
                id=attempt_id,
                profile_id=profile_id,
                user_display_name=display_name,
                module=module,
                set_id=chosen_set_id,
                mode=mode,
                started_at=now,
                finished_at=None,
                raw_score=None,
                scaled_score=None,
                answers_json="{}",
                voice_assignment_json=voice_assignment_json,
                play_counts_json=play_counts_json,
                status="in_progress",
            )
        )
        db.commit()

    timer_minutes = _timer_minutes_for(module, mode, settings, profile=profile)
    response: dict[str, Any] = {
        "attempt_id": attempt_id,
        "profile_id": profile_id,
        "module": module,
        "set_id": chosen_set_id,
        "mode": mode,
        "status": "in_progress",
        "started_at": now.isoformat(),
        "timer_minutes": timer_minutes,
        "remaining_seconds": _scaled_timer_seconds(timer_minutes, settings),
        "answers": {},
        "payload": to_public_payload(loaded),
    }
    if isinstance(loaded, HoerenSet):
        response["hoeren_meta"] = _build_hoeren_meta(loaded, {}, mode, settings)
    return response


def get_attempt(
    db_factory: sessionmaker[Session],
    settings: Settings,
    *,
    attempt_id: str,
    display_name: str,
    profile: "ExamProfile | None" = None,
) -> dict[str, Any] | None:
    """Load an existing attempt for resume or result display, owned by display_name."""
    with db_factory() as db:
        row = db.get(AttemptRow, attempt_id)
        if row is None or row.user_display_name != display_name:
            return None

    module: ModuleName = row.module  # type: ignore[assignment]
    mode: AttemptMode = row.mode  # type: ignore[assignment]
    active_profile = profile
    loaded = load_module_set(module, row.set_id, settings, profile=active_profile)
    answers = json.loads(row.answers_json or "{}")
    timer_minutes = _timer_minutes_for(module, mode, settings, profile=active_profile)

    remaining_seconds: int | None = None
    total_timer_sec = _scaled_timer_seconds(timer_minutes, settings)
    if total_timer_sec is not None and row.status == "in_progress":
        started_at = (
            row.started_at
            if row.started_at.tzinfo is not None
            else row.started_at.replace(tzinfo=timezone.utc)
        )
        elapsed = (utc_now() - started_at).total_seconds()
        remaining_seconds = max(0, int(total_timer_sec - elapsed))

    response: dict[str, Any] = {
        "attempt_id": row.id,
        "profile_id": row.profile_id,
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
    if isinstance(loaded, HoerenSet):
        play_counts = json.loads(row.play_counts_json or "{}")
        response["hoeren_meta"] = _build_hoeren_meta(
            loaded, play_counts, mode, settings
        )
    if isinstance(loaded, SchreibenSet):
        evals = json.loads(row.evaluations_json or "{}")
        response["evaluations"] = evals if mode == "practice" else {}
    if row.status == "submitted":
        if isinstance(loaded, (LesenSet, HoerenSet)):
            response["result"] = _format_submitted_result(
                loaded, answers, row, mode, settings, profile=active_profile
            )
        elif isinstance(loaded, SchreibenSet):
            evals = json.loads(row.evaluations_json or "{}")
            response["result"] = _format_schreiben_submitted_result(
                loaded, evals, row, mode, settings, profile=active_profile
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
    profile: "ExamProfile | None" = None,
) -> dict[str, Any] | None:
    """Score and finalize an attempt, recording wrong answers into the mistake bank."""
    with db_factory() as db:
        row = db.get(AttemptRow, attempt_id)
        if row is None or row.user_display_name != display_name:
            return None

        module: ModuleName = row.module  # type: ignore[assignment]
        mode: AttemptMode = row.mode  # type: ignore[assignment]
        loaded = load_module_set(module, row.set_id, settings, profile=profile)

        if not isinstance(loaded, (LesenSet, HoerenSet)):
            raise NotImplementedError(
                f"Submission for module '{module}' arrives in a later milestone."
            )

        current_answers = json.loads(row.answers_json or "{}")
        if row.status == "submitted":
            return _format_submitted_result(
                loaded, current_answers, row, mode, settings, profile=profile
            )

        if answers is not None:
            current_answers = {str(k): str(v) for k, v in answers.items()}
            row.answers_json = json.dumps(current_answers, ensure_ascii=False)

        scale_factor = _scale_factor_for(settings, profile=profile)
        if isinstance(loaded, LesenSet):
            scored = score_lesen(
                loaded, current_answers, scale_factor=scale_factor
            )
        else:
            scored = score_hoeren(
                loaded, current_answers, scale_factor=scale_factor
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

    return _format_submitted_result(
        loaded, current_answers, row, mode, settings, profile=profile
    )


def _format_submitted_result(
    loaded: LesenSet | HoerenSet,
    answers: dict[str, str],
    row: AttemptRow,
    mode: AttemptMode,
    settings: Settings,
    *,
    profile: "ExamProfile | None" = None,
) -> dict[str, Any]:
    scale_factor = _scale_factor_for(settings, profile=profile)
    if isinstance(loaded, LesenSet):
        scored = score_lesen(loaded, answers, scale_factor=scale_factor)
    else:
        scored = score_hoeren(loaded, answers, scale_factor=scale_factor)
    base: dict[str, Any] = {
        "attempt_id": row.id,
        "profile_id": row.profile_id,
        "module": row.module,
        "set_id": row.set_id,
        "mode": mode,
        "raw_score": scored["raw_score"],
        "max_raw": scored["max_raw"],
        "scaled_score": scored["scaled_score"],
        "max_scaled": scored["max_scaled"],
        "disclaimer": _disclaimer_for(profile),
        "feedback_hidden": mode != "practice",
    }
    if mode == "practice":
        base["items"] = scored["items"]
    else:
        base["items"] = []
    return base


def _resolve_hoeren_clip(
    hoeren_set: HoerenSet, item_id: str
) -> tuple[str, int, list[ScriptTurn]]:
    t2_clip = hoeren_clip_id_for_teil(hoeren_set.set_id, 2, "")
    t4_clip = hoeren_clip_id_for_teil(hoeren_set.set_id, 4, "")

    for teil in hoeren_set.teile:
        if isinstance(teil, HoerenTeil1):
            for it in teil.items:
                if it.id == item_id:
                    return it.id, int(it.plays), list(it.script)
        elif isinstance(teil, HoerenTeil2):
            if item_id == t2_clip or any(it.id == item_id for it in teil.items):
                return t2_clip, int(teil.plays), list(teil.script)
        elif isinstance(teil, HoerenTeil3):
            for it in teil.items:
                if it.id == item_id:
                    return it.id, int(it.plays), list(it.script)
        elif isinstance(teil, HoerenTeil4):
            if item_id == t4_clip or any(it.id == item_id for it in teil.items):
                return t4_clip, int(teil.plays), list(teil.script)

    raise FileNotFoundError(f"Unknown Hören item '{item_id}'.")


def prepare_hoeren_audio_request(
    db_factory: sessionmaker[Session],
    settings: Settings,
    *,
    attempt_id: str,
    item_id: str,
    display_name: str,
    voice_pool: list[VoiceSpec] | None = None,
    profile: "ExamProfile | None" = None,
) -> dict[str, Any] | None:
    """Validate ownership & play limit before synthesis without leaking keys."""
    with db_factory() as db:
        row = db.get(AttemptRow, attempt_id)
        if row is None or row.user_display_name != display_name:
            return None
        if row.module != "hoeren":
            raise ValueError("Audio playback is only supported for Hören attempts.")

        loaded = load_module_set("hoeren", row.set_id, settings, profile=profile)
        assert isinstance(loaded, HoerenSet)
        clip_id, max_plays, turns = _resolve_hoeren_clip(loaded, item_id)

        play_counts = json.loads(row.play_counts_json or "{}")
        used = int(play_counts.get(clip_id, 0))
        if row.mode in ("exam", "mock") and used >= max_plays:
            raise PermissionError(
                f"Play limit reached ({max_plays} play(s) allowed in {row.mode} mode)."
            )

        assignment = json.loads(row.voice_assignment_json or "{}")
        if not assignment:
            pool = voice_pool if voice_pool is not None else scan_voice_pool(settings)
            assignment = assign_hoeren_voices(loaded, pool, settings)
            row.voice_assignment_json = json.dumps(assignment, ensure_ascii=False)
            db.commit()

    clip_voices = (
        assignment.get("clips", {}).get(clip_id, {}).get("speakers", {})
    )
    return {
        "clip_id": clip_id,
        "mode": row.mode,
        "max_plays": None if row.mode == "practice" else max_plays,
        "used_before": used,
        "turns": turns,
        "speaker_voices": clip_voices,
    }


def record_hoeren_play(
    db_factory: sessionmaker[Session],
    *,
    attempt_id: str,
    clip_id: str,
    max_plays: int | None,
) -> int:
    """Atomically verify remaining plays and increment play count in DB."""
    with db_factory() as db:
        row = db.get(AttemptRow, attempt_id)
        if row is None:
            raise FileNotFoundError("Attempt not found.")
        play_counts = json.loads(row.play_counts_json or "{}")
        used = int(play_counts.get(clip_id, 0))
        if row.mode in ("exam", "mock") and max_plays is not None and used >= max_plays:
            raise PermissionError(
                f"Play limit reached ({max_plays} play(s) allowed in {row.mode} mode)."
            )
        new_count = used + 1
        play_counts[clip_id] = new_count
        row.play_counts_json = json.dumps(play_counts, ensure_ascii=False)
        db.commit()
        return new_count


def get_attempt_module_for_user(
    db_factory: sessionmaker[Session],
    *,
    attempt_id: str,
    display_name: str,
) -> str | None:
    """Return the module name for an attempt owned by display_name, or None."""
    with db_factory() as db:
        row = db.get(AttemptRow, attempt_id)
        if row is None or row.user_display_name != display_name:
            return None
        return str(row.module)


def _format_schreiben_submitted_result(
    loaded: SchreibenSet,
    evaluations: dict[str, dict[str, Any]],
    row: AttemptRow,
    mode: AttemptMode,
    settings: Settings,
    *,
    profile: "ExamProfile | None" = None,
) -> dict[str, Any]:
    task_max_raw = (
        profile.scoring.schreiben_task_max_raw if profile is not None else 10.0
    )
    scale_factor = _scale_factor_for(settings, profile=profile)
    raw_total = round(
        sum(
            float((evaluations.get(task.id) or {}).get("raw_score", 0.0))
            for task in loaded.tasks
        ),
        2,
    )
    max_raw = float(len(loaded.tasks) * task_max_raw)
    scaled_score = round(raw_total * scale_factor, 2)
    max_scaled = round(max_raw * scale_factor, 2)
    tasks_list = (
        [evaluations[task.id] for task in loaded.tasks if task.id in evaluations]
        if mode == "practice"
        else []
    )
    return {
        "attempt_id": row.id,
        "profile_id": row.profile_id,
        "module": "schreiben",
        "set_id": row.set_id,
        "mode": mode,
        "raw_score": raw_total,
        "max_raw": max_raw,
        "scaled_score": scaled_score,
        "max_scaled": max_scaled,
        "disclaimer": _disclaimer_for(profile),
        "feedback_hidden": mode != "practice",
        "items": [],
        "tasks": tasks_list,
    }


async def evaluate_schreiben_for_attempt(
    db_factory: sessionmaker[Session],
    settings: Settings,
    *,
    attempt_id: str,
    task_id: str,
    text: str,
    display_name: str,
    llm: LLMProvider,
    profile: "ExamProfile | None" = None,
) -> dict[str, Any] | None:
    """Evaluate one Schreiben task text, persist draft + evaluation, and return feedback."""
    with db_factory() as db:
        row = db.get(AttemptRow, attempt_id)
        if row is None or row.user_display_name != display_name:
            return None
        if row.module != "schreiben":
            raise ValueError("Evaluation is only supported for Schreiben attempts.")
        if row.status != "in_progress":
            raise ValueError("Attempt has already been submitted.")
        loaded = load_module_set("schreiben", row.set_id, settings, profile=profile)
        assert isinstance(loaded, SchreibenSet)
        task = next((t for t in loaded.tasks if t.id == task_id), None)
        if task is None:
            raise FileNotFoundError(f"Unknown Schreiben task '{task_id}'.")
        mode: AttemptMode = row.mode  # type: ignore[assignment]

    evaluation = await evaluate_schreiben_task(
        task=task, learner_text=text, llm=llm, settings=settings, profile=profile
    )
    evaluation["evaluated_text"] = text.strip()

    with db_factory() as db:
        row = db.get(AttemptRow, attempt_id)
        if row is None:
            return None
        answers = json.loads(row.answers_json or "{}")
        answers[task_id] = text
        row.answers_json = json.dumps(answers, ensure_ascii=False)
        evals = json.loads(row.evaluations_json or "{}")
        evals[task_id] = evaluation
        row.evaluations_json = json.dumps(evals, ensure_ascii=False)
        db.commit()

    if mode != "practice":
        return {
            "attempt_id": attempt_id,
            "task_id": task_id,
            "feedback_hidden": True,
            "raw_score": None,
        }
    return {
        "attempt_id": attempt_id,
        "task_id": task_id,
        "feedback_hidden": False,
        "evaluation": evaluation,
    }


async def submit_schreiben_attempt(
    db_factory: sessionmaker[Session],
    settings: Settings,
    *,
    attempt_id: str,
    display_name: str,
    answers: dict[str, str] | None,
    llm: LLMProvider,
    profile: "ExamProfile | None" = None,
) -> dict[str, Any] | None:
    """Evaluate all tasks in a Schreiben attempt, persist score + mistakes, and finalize."""
    with db_factory() as db:
        row = db.get(AttemptRow, attempt_id)
        if row is None or row.user_display_name != display_name:
            return None
        loaded = load_module_set("schreiben", row.set_id, settings, profile=profile)
        assert isinstance(loaded, SchreibenSet)
        mode: AttemptMode = row.mode  # type: ignore[assignment]
        current_answers = json.loads(row.answers_json or "{}")
        evals = json.loads(row.evaluations_json or "{}")
        if row.status == "submitted":
            return _format_schreiben_submitted_result(
                loaded, evals, row, mode, settings, profile=profile
            )
        if answers is not None:
            current_answers = {str(k): str(v) for k, v in answers.items()}

    for task in loaded.tasks:
        learner_text = str(current_answers.get(task.id, "") or "")
        existing = evals.get(task.id)
        if existing and existing.get("evaluated_text") == learner_text.strip():
            continue
        evaluated = await evaluate_schreiben_task(
            task=task,
            learner_text=learner_text,
            llm=llm,
            settings=settings,
            profile=profile,
        )
        evaluated["evaluated_text"] = learner_text.strip()
        evals[task.id] = evaluated

    scale_factor = _scale_factor_for(settings, profile=profile)
    raw_total = round(
        sum(float((evals.get(t.id) or {}).get("raw_score", 0.0)) for t in loaded.tasks),
        2,
    )
    scaled_score = round(raw_total * scale_factor, 2)
    now = utc_now()

    with db_factory() as db:
        row = db.get(AttemptRow, attempt_id)
        if row is None:
            return None
        row.answers_json = json.dumps(current_answers, ensure_ascii=False)
        row.evaluations_json = json.dumps(evals, ensure_ascii=False)
        row.raw_score = raw_total
        row.scaled_score = scaled_score
        row.finished_at = now
        row.status = "submitted"

        for task in loaded.tasks:
            ev = evals.get(task.id, {})
            missing_pts = [
                cp["point"]
                for cp in ev.get("content_points", [])
                if not cp.get("covered")
            ]
            if missing_pts or float(ev.get("raw_score", 0.0)) < 6.0:
                first_corr = (ev.get("corrections") or [None])[0]
                rationale = (
                    f"Missing points: {', '.join(missing_pts)}. "
                    if missing_pts
                    else ""
                ) + (
                    first_corr["explanation_en"]
                    if first_corr
                    else "Review word count, register, and task points."
                )
                db.add(
                    MistakeRow(
                        user_display_name=display_name,
                        module="schreiben",
                        item_id=task.id,
                        user_answer=str(current_answers.get(task.id, "") or "(empty)")[:400],
                        correct_answer=task.sample_solution,
                        rationale=rationale.strip(),
                        created_at=now,
                        reviewed_at=None,
                    )
                )
        db.commit()

    return _format_schreiben_submitted_result(
        loaded, evals, row, mode, settings, profile=profile
    )
