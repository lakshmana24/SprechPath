"""Progress dashboard aggregation, gentle streaks, and mistake-bank retry."""

from datetime import date, datetime, timedelta, timezone
import json
from typing import TYPE_CHECKING, Any

from sqlalchemy import desc, select
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings, resolve_repo_path
from app.content_bank import (
    HoerenSet,
    LesenSet,
    LesenTeil4,
    SchreibenSet,
    validate_content_file,
)
from app.db import (
    AttemptRow,
    ExamSessionRow,
    MistakeRow,
    MockExamRow,
    ReportRow,
    utc_now,
)
from app.mock_exam import map_sprechen_report_to_25
from app.time_utils import (
    compute_duration_seconds,
    compute_timezone_streak,
    ensure_utc,
    local_date,
    to_utc_iso,
)

if TYPE_CHECKING:
    from app.profiles import ExamProfile


def _compute_gentle_streak(dates: list[date]) -> dict[str, Any]:
    """Compute non-pressuring practice streak stats from active UTC dates."""
    if not dates:
        return {
            "active_days_last_7": 0,
            "current_streak_days": 0,
            "last_practice_date": None,
        }
    unique = sorted(set(dates))
    today = utc_now().date()
    week_ago = today - timedelta(days=6)
    active_last_7 = sum(1 for d in unique if week_ago <= d <= today)

    streak = 0
    cursor = today if today in unique else (today - timedelta(days=1) if (today - timedelta(days=1)) in unique else None)
    if cursor is not None:
        unique_set = set(unique)
        while cursor in unique_set:
            streak += 1
            cursor -= timedelta(days=1)

    return {
        "active_days_last_7": active_last_7,
        "current_streak_days": streak,
        "last_practice_date": unique[-1].isoformat(),
    }


def get_progress_dashboard(
    db_factory: sessionmaker[Session],
    settings: Settings,
    *,
    display_name: str,
    profile: "ExamProfile | None" = None,
    tz_name: str = "UTC",
) -> dict[str, Any]:
    """Aggregate per-skill timelines, recent mock exams, gentle streak, and mistake bank."""
    profile_id = profile.id if profile is not None else None
    with db_factory() as db:
        attempt_stmt = select(AttemptRow).where(
            AttemptRow.user_display_name == display_name,
            AttemptRow.status == "submitted",
        )
        if profile_id is not None:
            attempt_stmt = attempt_stmt.where(AttemptRow.profile_id == profile_id)
        attempts = db.execute(attempt_stmt.order_by(AttemptRow.started_at)).scalars().all()

        speaking_stmt = (
            select(ExamSessionRow, ReportRow)
            .join(ReportRow, ReportRow.session_id == ExamSessionRow.id)
            .where(
                ExamSessionRow.display_name == display_name,
                ExamSessionRow.status == "completed",
                ExamSessionRow.kind == "exam",
            )
        )
        if profile_id is not None:
            speaking_stmt = speaking_stmt.where(ExamSessionRow.profile_id == profile_id)
        speaking_rows = db.execute(speaking_stmt.order_by(ExamSessionRow.started_at)).all()

        sim_stmt = (
            select(ExamSessionRow)
            .where(
                ExamSessionRow.display_name == display_name,
                ExamSessionRow.status == "completed",
                ExamSessionRow.kind == "simulation",
            )
            .order_by(desc(ExamSessionRow.started_at))
        )
        if profile_id is not None:
            sim_stmt = sim_stmt.where(ExamSessionRow.profile_id == profile_id)
        sim_rows = db.execute(sim_stmt).scalars().all()

        mocks_stmt = select(MockExamRow).where(
            MockExamRow.user_display_name == display_name,
            MockExamRow.finished_at.is_not(None),
        )
        if profile_id is not None:
            mocks_stmt = mocks_stmt.where(MockExamRow.profile_id == profile_id)
        mocks = (
            db.execute(mocks_stmt.order_by(desc(MockExamRow.finished_at)).limit(10))
            .scalars()
            .all()
        )
        mistakes = (
            db.execute(
                select(MistakeRow)
                .where(
                    MistakeRow.user_display_name == display_name,
                    MistakeRow.reviewed_at.is_(None),
                )
                .order_by(desc(MistakeRow.created_at))
                .limit(50)
            )
            .scalars()
            .all()
        )

    skills: dict[str, list[dict[str, Any]]] = {
        "lesen": [],
        "hoeren": [],
        "schreiben": [],
        "sprechen": [],
    }
    active_timestamps: list[datetime] = []

    for att in attempts:
        active_timestamps.append(ensure_utc(att.finished_at or att.started_at))
        if att.module in skills:
            skills[att.module].append(
                {
                    "attempt_id": att.id,
                    "set_id": att.set_id,
                    "mode": att.mode,
                    "date": to_utc_iso(att.finished_at or att.started_at),
                    "duration_seconds": compute_duration_seconds(
                        att.started_at, att.finished_at
                    ),
                    "raw_score": att.raw_score,
                    "scaled_score": att.scaled_score,
                    "max_scaled": 25.0,
                }
            )

    for sess, rep in speaking_rows:
        active_timestamps.append(ensure_utc(sess.ended_at or sess.started_at))
        rep_json = json.loads(rep.json)
        mapped = map_sprechen_report_to_25(rep_json, settings, profile=profile)
        skills["sprechen"].append(
            {
                "session_id": sess.id,
                "date": to_utc_iso(sess.ended_at or sess.started_at),
                "duration_seconds": compute_duration_seconds(
                    sess.started_at, sess.ended_at
                ),
                "scaled_score": mapped["scaled_score"],
                "max_scaled": mapped["max_scaled"],
                "task_fulfilment": mapped["task_fulfilment_score"],
                "language": mapped["language_score"],
                "formula": mapped["formula"],
            }
        )

    recent_mocks = [
        {
            "mock_id": m.id,
            "started_at": to_utc_iso(m.started_at),
            "finished_at": to_utc_iso(m.finished_at),
            "total_score": m.total_score,
            "passed": m.passed,
            "breakdown": json.loads(m.breakdown_json) if m.breakdown_json else None,
        }
        for m in mocks
    ]

    mistake_list = [
        {
            "id": mk.id,
            "module": mk.module,
            "item_id": mk.item_id,
            "user_answer": mk.user_answer,
            "correct_answer": mk.correct_answer,
            "rationale": mk.rationale,
            "created_at": to_utc_iso(mk.created_at),
        }
        for mk in mistakes
    ]

    counts_by_module: dict[str, int] = {}
    for mk in mistakes:
        counts_by_module[mk.module] = counts_by_module.get(mk.module, 0) + 1

    for srow in sim_rows:
        active_timestamps.append(ensure_utc(srow.ended_at or srow.started_at))

    recent_simulations = [
        {
            "session_id": srow.id,
            "scenario_id": srow.scenario_id,
            "date": to_utc_iso(srow.ended_at or srow.started_at),
        }
        for srow in sim_rows[:10]
    ]

    return {
        "skills": skills,
        "simulations": {
            "completed_count": len(sim_rows),
            "recent": recent_simulations,
        },
        "recent_mocks": recent_mocks,
        "streak": compute_timezone_streak(active_timestamps, tz_name=tz_name),
        "mistakes": {
            "total_unreviewed": len(mistake_list),
            "by_module": counts_by_module,
            "items": mistake_list,
        },
        "sprechen_formula": (
            profile.scoring.sprechen_score_formula
            if profile is not None
            else settings.sprechen_score_formula
        ),
    }


def _lookup_content_item(
    settings: Settings,
    module: str,
    item_id: str,
    *,
    profile: "ExamProfile | None" = None,
) -> dict[str, Any] | None:
    """Resolve prompt, context, options, and answer_key from local content JSON."""
    base_root = (
        profile.resolve_content_dir()
        if profile is not None
        else resolve_repo_path(settings.content_dir)
    )
    mod_dir = base_root / module
    if not mod_dir.is_dir():
        return None
    for path in sorted(mod_dir.glob("*.json")):
        parsed = validate_content_file(path, module)  # type: ignore[arg-type]
        if isinstance(parsed, LesenSet):
            for teil in parsed.teile:
                for it in teil.items:
                    if it.id == item_id:
                        if isinstance(teil, LesenTeil4):
                            return {
                                "kind": "choice",
                                "module": "lesen",
                                "teil": 4,
                                "prompt": f"{it.person_name}: {it.situation}",
                                "context": "\n".join(
                                    f"{ad.label.upper()}) {ad.title} — {ad.body}"
                                    for ad in teil.ads
                                )
                                + "\nX) No matching ad",
                                "options": {
                                    **{ad.label: f"{ad.title}" for ad in teil.ads},
                                    "X": "No matching ad",
                                },
                                "answer_key": it.answer_key,
                                "rationale": it.rationale,
                            }
                        return {
                            "kind": "choice",
                            "module": "lesen",
                            "teil": teil.teil,
                            "prompt": it.prompt,
                            "context": f"{teil.title}\n{teil.body}",
                            "options": it.options,
                            "answer_key": it.answer_key,
                            "rationale": it.rationale,
                        }
        elif isinstance(parsed, HoerenSet):
            for teil in parsed.teile:
                for it in teil.items:
                    if it.id == item_id:
                        if int(teil.teil) == 1:
                            return {
                                "kind": "choice",
                                "module": "hoeren",
                                "teil": 1,
                                "prompt": it.prompt,
                                "context": "\n".join(
                                    f"{t.speaker}: {t.text}" for t in it.script
                                ),
                                "options": it.options,
                                "answer_key": it.answer_key,
                                "rationale": it.rationale,
                            }
                        if int(teil.teil) == 2:
                            return {
                                "kind": "choice",
                                "module": "hoeren",
                                "teil": 2,
                                "prompt": it.prompt,
                                "context": f"{teil.title}",
                                "options": {
                                    k: f"{v.icon} {v.label}"
                                    for k, v in teil.options.items()
                                },
                                "answer_key": it.answer_key,
                                "rationale": it.rationale,
                            }
                        if int(teil.teil) == 3:
                            return {
                                "kind": "choice",
                                "module": "hoeren",
                                "teil": 3,
                                "prompt": it.prompt,
                                "context": "\n".join(
                                    f"{t.speaker}: {t.text}" for t in it.script
                                ),
                                "options": {
                                    k: f"{v.icon} {v.label}"
                                    for k, v in it.options.items()
                                },
                                "answer_key": it.answer_key,
                                "rationale": it.rationale,
                            }
                        return {
                            "kind": "choice",
                            "module": "hoeren",
                            "teil": 4,
                            "prompt": it.statement,
                            "context": teil.title,
                            "options": {"richtig": "Richtig", "falsch": "Falsch"},
                            "answer_key": it.answer_key,
                            "rationale": it.rationale,
                        }
        elif isinstance(parsed, SchreibenSet):
            for task in parsed.tasks:
                if task.id == item_id:
                    return {
                        "kind": "review",
                        "module": "schreiben",
                        "teil": task.teil,
                        "prompt": task.situation,
                        "context": "Points: " + "; ".join(task.content_points),
                        "options": None,
                        "answer_key": task.sample_solution,
                        "rationale": task.rationale,
                    }
    return None


def get_mistake_retry_set(
    db_factory: sessionmaker[Session],
    settings: Settings,
    *,
    display_name: str,
    limit: int = 12,
    profile: "ExamProfile | None" = None,
) -> dict[str, Any]:
    """Return unreviewed mistake items formatted as a key-free retry practice set."""
    with db_factory() as db:
        rows = (
            db.execute(
                select(MistakeRow)
                .where(
                    MistakeRow.user_display_name == display_name,
                    MistakeRow.reviewed_at.is_(None),
                )
                .order_by(desc(MistakeRow.created_at))
                .limit(limit)
            )
            .scalars()
            .all()
        )

    items: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str]] = set()
    for row in rows:
        dedupe = (row.module, row.item_id)
        if dedupe in seen_keys:
            continue
        seen_keys.add(dedupe)

        looked_up = _lookup_content_item(
            settings, row.module, row.item_id, profile=profile
        )
        if looked_up and looked_up["kind"] == "choice":
            items.append(
                {
                    "mistake_id": row.id,
                    "kind": "choice",
                    "module": row.module,
                    "item_id": row.item_id,
                    "teil": looked_up["teil"],
                    "prompt": looked_up["prompt"],
                    "context": looked_up["context"],
                    "options": looked_up["options"],
                    "previous_answer": row.user_answer,
                }
            )
        else:
            items.append(
                {
                    "mistake_id": row.id,
                    "kind": "review",
                    "module": row.module,
                    "item_id": row.item_id,
                    "prompt": looked_up["prompt"] if looked_up else row.item_id,
                    "context": looked_up["context"] if looked_up else "",
                    "previous_answer": row.user_answer,
                    "sample_or_correction": row.correct_answer,
                    "rationale": row.rationale,
                }
            )

    return {"items": items, "count": len(items)}


def submit_mistake_retry(
    db_factory: sessionmaker[Session],
    settings: Settings,
    *,
    display_name: str,
    answers: dict[str, str],
    reviewed_ids: list[int],
) -> dict[str, Any]:
    """Grade retry answers and mark mastered / acknowledged mistakes as reviewed."""
    now = utc_now()
    results: list[dict[str, Any]] = []
    correct_count = 0

    with db_factory() as db:
        all_unreviewed = (
            db.execute(
                select(MistakeRow).where(
                    MistakeRow.user_display_name == display_name,
                    MistakeRow.reviewed_at.is_(None),
                )
            )
            .scalars()
            .all()
        )
        by_id = {row.id: row for row in all_unreviewed}

        for str_id, user_ans in answers.items():
            try:
                mid = int(str_id)
            except ValueError:
                continue
            row = by_id.get(mid)
            if row is None:
                continue
            clean_ans = user_ans.strip()
            is_correct = bool(clean_ans) and (
                clean_ans.lower() == row.correct_answer.strip().lower()
            )
            if is_correct:
                correct_count += 1
                # Mark all unreviewed rows for this same item mastered.
                for other in all_unreviewed:
                    if other.module == row.module and other.item_id == row.item_id:
                        other.reviewed_at = now
            results.append(
                {
                    "mistake_id": mid,
                    "item_id": row.item_id,
                    "module": row.module,
                    "user_answer": clean_ans,
                    "correct_answer": row.correct_answer,
                    "correct": is_correct,
                    "rationale": row.rationale,
                }
            )

        for mid in reviewed_ids:
            row = by_id.get(mid)
            if row is not None:
                row.reviewed_at = now

        db.commit()

    return {
        "graded_count": len(results),
        "correct_count": correct_count,
        "results": results,
    }


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def get_unified_history(
    db_factory: sessionmaker[Session],
    settings: Settings,
    *,
    display_name: str,
    profile: "ExamProfile | None" = None,
    kind: str | None = None,
    days: int | None = None,
) -> dict[str, Any]:
    """Return one unified newest-first history across attempts, sessions, and mocks."""
    profile_id = profile.id if profile is not None else None
    cutoff = utc_now() - timedelta(days=days) if days and days > 0 else None
    kind_filter = (kind or "").strip().lower() or None

    entries: list[dict[str, Any]] = []

    with db_factory() as db:
        if kind_filter in (None, "all", "lesen", "hoeren", "schreiben"):
            att_stmt = select(AttemptRow).where(
                AttemptRow.user_display_name == display_name
            )
            if profile_id is not None:
                att_stmt = att_stmt.where(AttemptRow.profile_id == profile_id)
            if kind_filter in ("lesen", "hoeren", "schreiben"):
                att_stmt = att_stmt.where(AttemptRow.module == kind_filter)
            for att in db.execute(att_stmt).scalars().all():
                ts = _ensure_utc(att.finished_at or att.started_at)
                if cutoff is not None and ts < cutoff:
                    continue
                entries.append(
                    {
                        "id": att.id,
                        "kind": att.module,
                        "profile_id": att.profile_id,
                        "title": f"{att.module.capitalize()} · {att.set_id}",
                        "mode": att.mode,
                        "status": att.status,
                        "started_at": to_utc_iso(att.started_at),
                        "finished_at": to_utc_iso(att.finished_at),
                        "duration_seconds": compute_duration_seconds(
                            att.started_at, att.finished_at
                        ),
                        "score": att.scaled_score,
                        "max_score": (
                            profile.module_max_scaled(att.module)
                            if profile is not None
                            else 25.0
                        ),
                        "passed": None,
                        "link": f"/{att.module}/{att.id}",
                    }
                )

        if kind_filter in (None, "all", "sprechen", "simulation"):
            sess_rows = db.execute(
                select(ExamSessionRow, ReportRow.session_id)
                .outerjoin(ReportRow, ReportRow.session_id == ExamSessionRow.id)
                .where(ExamSessionRow.display_name == display_name)
                .where(
                    ExamSessionRow.profile_id == profile_id
                    if profile_id is not None
                    else True
                )
            ).all()
            for sess, report_id in sess_rows:
                sess_kind = getattr(sess, "kind", "exam")
                item_kind = "simulation" if sess_kind == "simulation" else "sprechen"
                if kind_filter in ("sprechen", "simulation") and item_kind != kind_filter:
                    continue
                ts = _ensure_utc(sess.ended_at or sess.started_at)
                if cutoff is not None and ts < cutoff:
                    continue
                sim_title = (
                    f"Simulation · {sess.scenario_id}"
                    if item_kind == "simulation" and sess.scenario_id
                    else "Simulation session"
                    if item_kind == "simulation"
                    else "Sprechen exam"
                )
                entries.append(
                    {
                        "id": sess.id,
                        "kind": item_kind,
                        "profile_id": sess.profile_id,
                        "title": sim_title,
                        "mode": "simulation" if item_kind == "simulation" else "exam",
                        "status": sess.status,
                        "started_at": to_utc_iso(sess.started_at),
                        "finished_at": to_utc_iso(sess.ended_at),
                        "duration_seconds": compute_duration_seconds(
                            sess.started_at, sess.ended_at
                        ),
                        "score": None,
                        "max_score": (
                            float(profile.scoring.oral_max)
                            if profile is not None and item_kind == "sprechen"
                            else None
                        ),
                        "passed": None,
                        "link": f"/report/{sess.id}" if report_id is not None else None,
                    }
                )

        if kind_filter in (None, "all", "mock"):
            mock_stmt = select(MockExamRow).where(
                MockExamRow.user_display_name == display_name
            )
            if profile_id is not None:
                mock_stmt = mock_stmt.where(MockExamRow.profile_id == profile_id)
            for mock in db.execute(mock_stmt).scalars().all():
                ts = _ensure_utc(mock.finished_at or mock.started_at)
                if cutoff is not None and ts < cutoff:
                    continue
                # Measure mock duration as the sum of module durations (excluding breaks).
                module_secs = 0
                has_dur = False
                for aid in (
                    mock.lesen_attempt_id,
                    mock.hoeren_attempt_id,
                    mock.schreiben_attempt_id,
                ):
                    if not aid:
                        continue
                    a_row = db.get(AttemptRow, aid)
                    d_sec = (
                        compute_duration_seconds(a_row.started_at, a_row.finished_at)
                        if a_row is not None
                        else None
                    )
                    if d_sec is not None:
                        module_secs += d_sec
                        has_dur = True
                if mock.sprechen_session_id:
                    s_row = db.get(ExamSessionRow, mock.sprechen_session_id)
                    d_sec = (
                        compute_duration_seconds(s_row.started_at, s_row.ended_at)
                        if s_row is not None
                        else None
                    )
                    if d_sec is not None:
                        module_secs += d_sec
                        has_dur = True
                entries.append(
                    {
                        "id": mock.id,
                        "kind": "mock",
                        "profile_id": mock.profile_id,
                        "title": "Full Mock Exam",
                        "mode": "mock",
                        "status": "completed" if mock.finished_at else "in_progress",
                        "started_at": to_utc_iso(mock.started_at),
                        "finished_at": to_utc_iso(mock.finished_at),
                        "duration_seconds": module_secs if has_dur else None,
                        "score": mock.total_score,
                        "max_score": (
                            float(profile.scoring.total_max)
                            if profile is not None
                            else 100.0
                        ),
                        "passed": mock.passed,
                        "link": f"/mock/{mock.id}",
                    }
                )

    entries.sort(key=lambda item: item["started_at"], reverse=True)
    _ = settings
    return {"items": entries, "count": len(entries)}


def get_all_exams_activity(
    db_factory: sessionmaker[Session],
    *,
    display_name: str,
    user_id: str | None,
    default_profile_id: str,
    profiles_map: dict[str, "ExamProfile"],
    tz_name: str = "UTC",
) -> dict[str, Any]:
    """Return activity-only metrics across enrolled exams without combining scores."""
    from app.db import UserExamRow

    with db_factory() as db:
        enrolled_rows = []
        if user_id:
            enrolled_rows = (
                db.execute(
                    select(UserExamRow).where(UserExamRow.user_id == user_id)
                )
                .scalars()
                .all()
            )
        if not enrolled_rows:
            enrolled_ids = [default_profile_id]
            active_id = default_profile_id
        else:
            enrolled_ids = [r.profile_id for r in enrolled_rows]
            active_id = next(
                (r.profile_id for r in enrolled_rows if r.is_active),
                enrolled_ids[0],
            )

        attempts = (
            db.execute(
                select(AttemptRow).where(
                    AttemptRow.user_display_name == display_name,
                    AttemptRow.status == "submitted",
                )
            )
            .scalars()
            .all()
        )
        sessions = (
            db.execute(
                select(ExamSessionRow).where(
                    ExamSessionRow.display_name == display_name,
                    ExamSessionRow.status == "completed",
                )
            )
            .scalars()
            .all()
        )
        mistakes = (
            db.execute(
                select(MistakeRow).where(
                    MistakeRow.user_display_name == display_name,
                    MistakeRow.reviewed_at.is_(None),
                )
            )
            .scalars()
            .all()
        )

    active_timestamps: list[datetime] = []
    total_seconds = 0.0
    per_exam_sessions: dict[str, int] = {pid: 0 for pid in enrolled_ids}
    per_exam_last_date: dict[str, str | None] = {pid: None for pid in enrolled_ids}
    per_exam_mistakes: dict[str, int] = {pid: 0 for pid in enrolled_ids}

    def _record_item(pid: str, start_dt: datetime, end_dt: datetime | None) -> None:
        s_utc = ensure_utc(start_dt)
        e_utc = ensure_utc(end_dt) if end_dt else s_utc
        active_timestamps.append(e_utc)
        day = local_date(e_utc, tz_name).isoformat()
        nonlocal total_seconds
        dur = (e_utc - s_utc).total_seconds()
        if 0 < dur < 14400:
            total_seconds += dur
        per_exam_sessions[pid] = per_exam_sessions.get(pid, 0) + 1
        prev = per_exam_last_date.get(pid)
        if prev is None or day > prev:
            per_exam_last_date[pid] = day

    for att in attempts:
        _record_item(att.profile_id, att.started_at, att.finished_at)
    for sess in sessions:
        _record_item(sess.profile_id, sess.started_at, sess.ended_at)
    for mk in mistakes:
        mk_pid = getattr(mk, "profile_id", None) or active_id
        per_exam_mistakes[mk_pid] = per_exam_mistakes.get(mk_pid, 0) + 1

    streak_info = compute_timezone_streak(active_timestamps, tz_name=tz_name)
    active_dates_total = len({local_date(ts, tz_name) for ts in active_timestamps})

    exam_summaries = []
    for pid in dict.fromkeys([*enrolled_ids, *per_exam_sessions.keys()]):
        prof = profiles_map.get(pid)
        exam_summaries.append(
            {
                "profile_id": pid,
                "display_name": prof.display_name if prof else pid,
                "short_label": prof.short_label if prof else pid,
                "is_active": pid == active_id,
                "session_count": per_exam_sessions.get(pid, 0),
                "unreviewed_mistakes": per_exam_mistakes.get(pid, 0),
                "last_practice_date": per_exam_last_date.get(pid),
            }
        )

    return {
        "streak_days": streak_info["current_streak_days"],
        "active_days_last_7": streak_info["active_days_last_7"],
        "active_days_total": active_dates_total,
        "weekly_rhythm": streak_info["weekly_rhythm"],
        "timezone": streak_info["timezone"],
        "total_practice_minutes": int(round(total_seconds / 60.0)),
        "session_count": len(attempts) + len(sessions),
        "exams": exam_summaries,
    }
