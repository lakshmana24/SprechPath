"""Full 4-module Goethe A2 mock exam orchestration and Sprechen /25 mapping."""

import json
from typing import Any
from uuid import uuid4

from sqlalchemy.orm import Session, sessionmaker

from app.attempts import get_attempt, start_attempt
from app.config import Settings
from app.content_bank import list_modules_summary
from app.db import AttemptRow, ExamSessionRow, MockExamRow, ReportRow, utc_now

PRACTICE_DISCLAIMER = (
    "Practice estimate only, not an official result. "
    "SprechPath is not affiliated with the Goethe-Institut or telc. "
    "Sprechen is a rough estimate and pronunciation is not assessed in this version."
)


def map_sprechen_report_to_25(
    report_data: dict[str, Any] | None,
    settings: Settings,
) -> dict[str, Any]:
    """Map Sprechen 1–5 rubric scores (without pronunciation) to a 0–25 estimate."""
    formula = settings.sprechen_score_formula.strip().lower()
    if not report_data:
        return {
            "scaled_score": 0.0,
            "max_scaled": 25.0,
            "formula": formula,
            "task_fulfilment_score": None,
            "language_score": None,
            "note": "No Sprechen report available; pronunciation is not assessed.",
        }

    tf = (report_data.get("task_fulfilment") or {}).get("score")
    lang = (report_data.get("language") or {}).get("score")
    if tf is None or lang is None:
        return {
            "scaled_score": 0.0,
            "max_scaled": 25.0,
            "formula": formula,
            "task_fulfilment_score": tf,
            "language_score": lang,
            "note": "Incomplete Sprechen rubric scores; pronunciation is not assessed.",
        }

    total_rubric = float(tf) + float(lang)  # 2.0 .. 10.0
    if formula == "conservative":
        # Caps maximum at 20/25 when pronunciation (0..5) is unassessed.
        scaled = round((total_rubric / 10.0) * 20.0, 2)
    else:
        # "default": maps average of task_fulfilment + language linearly onto 0..25 (3+3 -> 15.0 pass).
        scaled = round((total_rubric / 10.0) * 25.0, 2)

    return {
        "scaled_score": max(0.0, min(25.0, scaled)),
        "max_scaled": 25.0,
        "formula": formula,
        "task_fulfilment_score": int(tf),
        "language_score": int(lang),
        "note": (
            f"Rough estimate using '{formula}' formula from task fulfilment + language "
            "(pronunciation is not assessed in this version)."
        ),
    }


def start_mock_exam(
    db_factory: sessionmaker[Session],
    settings: Settings,
    *,
    display_name: str,
    voice_pool: list[Any] | None = None,
) -> dict[str, Any]:
    """Create a 4-module mock exam and launch Lesen (timer starts now; later modules start after breaks)."""
    summary = list_modules_summary(settings)
    missing = [mod for mod in ("lesen", "hoeren", "schreiben") if not summary.get(mod)]
    if missing:
        raise ValueError(
            f"Cannot start full mock exam; no available sets for: {', '.join(missing)}."
        )

    lesen_attempt = start_attempt(
        db_factory,
        settings,
        display_name=display_name,
        module="lesen",
        set_id=None,
        mode="mock",
        voice_pool=voice_pool,
    )
    mock_id = str(uuid4())
    now = utc_now()

    with db_factory() as db:
        db.add(
            MockExamRow(
                id=mock_id,
                user_display_name=display_name,
                started_at=now,
                finished_at=None,
                lesen_attempt_id=lesen_attempt["attempt_id"],
                hoeren_attempt_id=None,
                schreiben_attempt_id=None,
                sprechen_session_id=None,
                total_score=None,
                passed=None,
                breakdown_json=None,
            )
        )
        db.commit()

    state = get_mock_exam_state(
        db_factory, settings, mock_id=mock_id, display_name=display_name
    )
    assert state is not None
    return state


def advance_mock_exam(
    db_factory: sessionmaker[Session],
    settings: Settings,
    *,
    mock_id: str,
    display_name: str,
    voice_pool: list[Any] | None = None,
) -> dict[str, Any] | None:
    """Start the next written module after a break screen with a fresh timer."""
    with db_factory() as db:
        row = db.get(MockExamRow, mock_id)
        if row is None or row.user_display_name != display_name:
            return None
        if row.finished_at is not None:
            return get_mock_exam_state(
                db_factory, settings, mock_id=mock_id, display_name=display_name
            )
        lesen_row = db.get(AttemptRow, row.lesen_attempt_id) if row.lesen_attempt_id else None
        hoeren_row = db.get(AttemptRow, row.hoeren_attempt_id) if row.hoeren_attempt_id else None

    if lesen_row is not None and lesen_row.status == "submitted" and row.hoeren_attempt_id is None:
        hoeren_attempt = start_attempt(
            db_factory,
            settings,
            display_name=display_name,
            module="hoeren",
            set_id=None,
            mode="mock",
            voice_pool=voice_pool,
        )
        with db_factory() as db:
            row = db.get(MockExamRow, mock_id)
            if row is not None and row.hoeren_attempt_id is None:
                row.hoeren_attempt_id = hoeren_attempt["attempt_id"]
                db.commit()
    elif (
        hoeren_row is not None
        and hoeren_row.status == "submitted"
        and row.schreiben_attempt_id is None
    ):
        schreiben_attempt = start_attempt(
            db_factory,
            settings,
            display_name=display_name,
            module="schreiben",
            set_id=None,
            mode="mock",
            voice_pool=voice_pool,
        )
        with db_factory() as db:
            row = db.get(MockExamRow, mock_id)
            if row is not None and row.schreiben_attempt_id is None:
                row.schreiben_attempt_id = schreiben_attempt["attempt_id"]
                db.commit()

    return get_mock_exam_state(
        db_factory, settings, mock_id=mock_id, display_name=display_name
    )


def link_sprechen_session_to_mock(
    db_factory: sessionmaker[Session],
    *,
    mock_id: str,
    display_name: str,
    session_id: str,
) -> bool:
    """Attach an active Sprechen session ID to an existing mock exam."""
    with db_factory() as db:
        row = db.get(MockExamRow, mock_id)
        if row is None or row.user_display_name != display_name or row.finished_at is not None:
            return False
        row.sprechen_session_id = session_id
        db.commit()
        return True


def finalize_mock_exam(
    db_factory: sessionmaker[Session],
    settings: Settings,
    *,
    mock_id: str,
    display_name: str,
) -> dict[str, Any] | None:
    """Compute final 100-point mock result once Sprechen finishes and unlock feedback."""
    with db_factory() as db:
        row = db.get(MockExamRow, mock_id)
        if row is None or row.user_display_name != display_name:
            return None
        if row.finished_at is not None and row.breakdown_json:
            return get_mock_exam_state(
                db_factory, settings, mock_id=mock_id, display_name=display_name
            )

        lesen_row = db.get(AttemptRow, row.lesen_attempt_id) if row.lesen_attempt_id else None
        hoeren_row = db.get(AttemptRow, row.hoeren_attempt_id) if row.hoeren_attempt_id else None
        schreiben_row = (
            db.get(AttemptRow, row.schreiben_attempt_id) if row.schreiben_attempt_id else None
        )
        sprechen_report = (
            db.get(ReportRow, row.sprechen_session_id) if row.sprechen_session_id else None
        )

    if (
        lesen_row is None
        or hoeren_row is None
        or schreiben_row is None
        or lesen_row.status != "submitted"
        or hoeren_row.status != "submitted"
        or schreiben_row.status != "submitted"
        or sprechen_report is None
    ):
        raise ValueError("All 4 modules must be completed before finalizing the mock exam.")

    report_json = json.loads(sprechen_report.json)
    sprechen_mapped = map_sprechen_report_to_25(report_json, settings)

    lesen_scaled = float(lesen_row.scaled_score or 0.0)
    hoeren_scaled = float(hoeren_row.scaled_score or 0.0)
    schreiben_scaled = float(schreiben_row.scaled_score or 0.0)
    oral_scaled = float(sprechen_mapped["scaled_score"])

    written_total = round(lesen_scaled + hoeren_scaled + schreiben_scaled, 2)
    total_score = round(written_total + oral_scaled, 2)
    passed = (
        total_score >= settings.pass_total
        and written_total >= settings.pass_written_min
        and oral_scaled >= settings.pass_oral_min
    )

    breakdown: dict[str, Any] = {
        "written_total": written_total,
        "written_max": 75.0,
        "oral_total": oral_scaled,
        "oral_max": 25.0,
        "total_score": total_score,
        "total_max": 100.0,
        "pass_rules": {
            "pass_total": settings.pass_total,
            "pass_written_min": settings.pass_written_min,
            "pass_oral_min": settings.pass_oral_min,
        },
        "passed": passed,
        "disclaimer": PRACTICE_DISCLAIMER,
        "modules": {
            "lesen": {
                "set_id": lesen_row.set_id,
                "raw_score": float(lesen_row.raw_score or 0.0),
                "max_raw": 20.0,
                "scaled_score": lesen_scaled,
                "max_scaled": 25.0,
            },
            "hoeren": {
                "set_id": hoeren_row.set_id,
                "raw_score": float(hoeren_row.raw_score or 0.0),
                "max_raw": 20.0,
                "scaled_score": hoeren_scaled,
                "max_scaled": 25.0,
            },
            "schreiben": {
                "set_id": schreiben_row.set_id,
                "raw_score": float(schreiben_row.raw_score or 0.0),
                "max_raw": 20.0,
                "scaled_score": schreiben_scaled,
                "max_scaled": 25.0,
            },
            "sprechen": {
                "session_id": row.sprechen_session_id,
                **sprechen_mapped,
                "report": report_json,
            },
        },
    }

    with db_factory() as db:
        row = db.get(MockExamRow, mock_id)
        if row is None:
            return None
        row.finished_at = utc_now()
        row.total_score = total_score
        row.passed = passed
        row.breakdown_json = json.dumps(breakdown, ensure_ascii=False)
        db.commit()

    return get_mock_exam_state(
        db_factory, settings, mock_id=mock_id, display_name=display_name
    )


def get_mock_exam_state(
    db_factory: sessionmaker[Session],
    settings: Settings,
    *,
    mock_id: str,
    display_name: str,
) -> dict[str, Any] | None:
    """Return mock exam stage, active attempt (for resume), or unlocked final 100-pt result."""
    with db_factory() as db:
        row = db.get(MockExamRow, mock_id)
        if row is None or row.user_display_name != display_name:
            return None
        lesen_row = db.get(AttemptRow, row.lesen_attempt_id) if row.lesen_attempt_id else None
        hoeren_row = db.get(AttemptRow, row.hoeren_attempt_id) if row.hoeren_attempt_id else None
        schreiben_row = (
            db.get(AttemptRow, row.schreiben_attempt_id) if row.schreiben_attempt_id else None
        )
        sprechen_sess = (
            db.get(ExamSessionRow, row.sprechen_session_id) if row.sprechen_session_id else None
        )
        sprechen_report = (
            db.get(ReportRow, row.sprechen_session_id) if row.sprechen_session_id else None
        )

    if row.finished_at is not None and row.breakdown_json:
        return {
            "mock_id": row.id,
            "stage": "completed",
            "started_at": row.started_at.isoformat(),
            "finished_at": row.finished_at.isoformat(),
            "module_statuses": {
                "lesen": "submitted",
                "hoeren": "submitted",
                "schreiben": "submitted",
                "sprechen": "completed",
            },
            "active_attempt": None,
            "result": json.loads(row.breakdown_json),
        }

    # Auto-finalize if all 3 written + Sprechen report are done.
    if (
        lesen_row is not None
        and lesen_row.status == "submitted"
        and hoeren_row is not None
        and hoeren_row.status == "submitted"
        and schreiben_row is not None
        and schreiben_row.status == "submitted"
        and sprechen_report is not None
    ):
        return finalize_mock_exam(
            db_factory, settings, mock_id=mock_id, display_name=display_name
        )

    def _status_of(att: AttemptRow | None) -> str:
        if att is None:
            return "pending"
        return att.status

    statuses = {
        "lesen": _status_of(lesen_row),
        "hoeren": _status_of(hoeren_row),
        "schreiben": _status_of(schreiben_row),
        "sprechen": (
            "completed"
            if sprechen_report is not None
            else ("in_progress" if sprechen_sess and sprechen_sess.status == "in_progress" else "pending")
        ),
    }

    active_attempt: dict[str, Any] | None = None
    if lesen_row is None or lesen_row.status != "submitted":
        stage = "lesen"
        if lesen_row is not None:
            active_attempt = get_attempt(
                db_factory,
                settings,
                attempt_id=lesen_row.id,
                display_name=display_name,
            )
    elif hoeren_row is None:
        stage = "break_hoeren"
    elif hoeren_row.status != "submitted":
        stage = "hoeren"
        active_attempt = get_attempt(
            db_factory,
            settings,
            attempt_id=hoeren_row.id,
            display_name=display_name,
        )
    elif schreiben_row is None:
        stage = "break_schreiben"
    elif schreiben_row.status != "submitted":
        stage = "schreiben"
        active_attempt = get_attempt(
            db_factory,
            settings,
            attempt_id=schreiben_row.id,
            display_name=display_name,
        )
    else:
        stage = "break_sprechen"

    return {
        "mock_id": row.id,
        "stage": stage,
        "started_at": row.started_at.isoformat(),
        "finished_at": None,
        "module_statuses": statuses,
        "active_attempt": active_attempt,
        "result": None,
    }
