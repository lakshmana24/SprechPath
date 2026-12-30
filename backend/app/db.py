"""SQLAlchemy 2 database engine, ORM models (no audio columns), and persistence helpers."""

from datetime import datetime, timezone
import logging
from pathlib import Path
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Engine,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    create_engine,
    desc,
    select,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

_BACKEND_ROOT = Path(__file__).resolve().parents[1]
_DEFAULT_DB_FILENAME = "rumzhi.db"
_LEGACY_DB_FILENAME = "sprechpath.db"
_db_logger = logging.getLogger("rumzhi.db")


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


def resolve_database_url(
    database_url: str, *, backend_root: Path | None = None
) -> str:
    """Resolve relative SQLite URLs against the backend root directory.

    If configured to use ``rumzhi.db`` and that file is missing while an
    existing ``sprechpath.db`` file is present, fall back to the legacy file
    with a warning so prior local data remains accessible.
    """
    prefix = "sqlite:///./"
    if database_url.startswith(prefix):
        root = backend_root or _BACKEND_ROOT
        rel_path = database_url[len(prefix) :]
        abs_path = (root / rel_path).resolve()
        if rel_path == _DEFAULT_DB_FILENAME and not abs_path.exists():
            legacy_path = (root / _LEGACY_DB_FILENAME).resolve()
            if legacy_path.exists():
                _db_logger.warning(
                    "Database '%s' not found; falling back to existing '%s'. "
                    "Rename '%s' to '%s' to complete migration.",
                    abs_path.name,
                    legacy_path.name,
                    legacy_path.name,
                    abs_path.name,
                )
                return f"sqlite:///{legacy_path.as_posix()}"
        return f"sqlite:///{abs_path.as_posix()}"
    return database_url


class Base(DeclarativeBase):
    """Declarative base for Rumzhi SQLAlchemy models."""


class UserRow(Base):
    """Registered user account (username/password with Argon2id; no email or photo)."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('owner', 'user')", name="ck_users_role"),
        UniqueConstraint("username_lower", name="uq_users_username_lower"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    username: Mapped[str] = mapped_column(String(40), nullable=False)
    username_lower: Mapped[str] = mapped_column(
        String(40), index=True, nullable=False
    )
    password_hash: Mapped[str] = mapped_column(Text, nullable=False, default="")
    needs_password: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    display_name: Mapped[str] = mapped_column(String(64), nullable=False)
    avatar_id: Mapped[str] = mapped_column(
        String(32), nullable=False, default="avatar-01"
    )
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC")
    role: Mapped[str] = mapped_column(String(16), nullable=False, default="user")
    terms_version_accepted: Mapped[str | None] = mapped_column(
        String(16), nullable=True
    )
    terms_accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    age_confirmed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class AuthSessionRow(Base):
    """Server-side login session (stores SHA-256 hash of opaque token, never raw token)."""

    __tablename__ = "auth_sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class ExamSessionRow(Base):
    """Persisted metadata for one mock speaking exam session."""

    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str | None] = mapped_column(
        String(36), index=True, nullable=True
    )
    profile_id: Mapped[str] = mapped_column(
        String(64), index=True, nullable=False, default="de-goethe-a2"
    )
    kind: Mapped[str] = mapped_column(
        String(16), index=True, nullable=False, default="exam"
    )
    scenario_id: Mapped[str | None] = mapped_column(
        String(64), index=True, nullable=True
    )
    display_name: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    voice_seed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    voice_assignment_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    card_assignment_json: Mapped[str | None] = mapped_column(Text, nullable=True)


class TurnRow(Base):
    """Persisted transcript turn (user STT/interim or bot output; never audio)."""

    __tablename__ = "turns"
    __table_args__ = (
        CheckConstraint(
            "source IN ('stt', 'interim', 'bot')",
            name="ck_turns_source",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("sessions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    part: Mapped[str] = mapped_column(String(16), nullable=False)
    speaker: Mapped[str] = mapped_column(String(16), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class ReportRow(Base):
    """Persisted JSON feedback report for a completed session."""

    __tablename__ = "reports"

    session_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("sessions.id", ondelete="CASCADE"),
        primary_key=True,
    )
    json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class AttemptRow(Base):
    """Persisted written/listening module attempt (no raw audio)."""

    __tablename__ = "attempts"
    __table_args__ = (
        CheckConstraint(
            "mode IN ('practice', 'exam', 'mock')",
            name="ck_attempts_mode",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str | None] = mapped_column(
        String(36), index=True, nullable=True
    )
    profile_id: Mapped[str] = mapped_column(
        String(64), index=True, nullable=False, default="de-goethe-a2"
    )
    user_display_name: Mapped[str] = mapped_column(
        String(64), index=True, nullable=False
    )
    module: Mapped[str] = mapped_column(String(16), nullable=False)
    set_id: Mapped[str] = mapped_column(String(32), nullable=False)
    mode: Mapped[str] = mapped_column(String(16), nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    raw_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    scaled_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    answers_json: Mapped[str] = mapped_column(Text, nullable=False)
    voice_assignment_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    play_counts_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    evaluations_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)


class MistakeRow(Base):
    """Persisted user mistake item for mistake-bank review."""

    __tablename__ = "mistakes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str | None] = mapped_column(
        String(36), index=True, nullable=True
    )
    user_display_name: Mapped[str] = mapped_column(
        String(64), index=True, nullable=False
    )
    module: Mapped[str] = mapped_column(String(16), nullable=False)
    item_id: Mapped[str] = mapped_column(String(64), nullable=False)
    user_answer: Mapped[str] = mapped_column(Text, nullable=False)
    correct_answer: Mapped[str] = mapped_column(Text, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class MockExamRow(Base):
    """Persisted full multi-module mock exam (no audio columns)."""

    __tablename__ = "mock_exams"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str | None] = mapped_column(
        String(36), index=True, nullable=True
    )
    profile_id: Mapped[str] = mapped_column(
        String(64), index=True, nullable=False, default="de-goethe-a2"
    )
    user_display_name: Mapped[str] = mapped_column(
        String(64), index=True, nullable=False
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    lesen_attempt_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    hoeren_attempt_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    schreiben_attempt_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    sprechen_session_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    total_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    passed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    breakdown_json: Mapped[str | None] = mapped_column(Text, nullable=True)


class UserExamRow(Base):
    """Enrolled exam profile per user, with exactly one active profile at a time."""

    __tablename__ = "user_exams"
    __table_args__ = (
        UniqueConstraint("user_id", "profile_id", name="uq_user_exams_user_profile"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    profile_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    enrolled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


def create_db_engine(database_url: str) -> Engine:
    """Create a SQLAlchemy engine for the configured database URL."""
    resolved = resolve_database_url(database_url)
    connect_args = {"check_same_thread": False} if resolved.startswith("sqlite") else {}
    return create_engine(resolved, connect_args=connect_args, future=True)


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Return a SQLAlchemy session factory bound to engine."""
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def init_db(engine: Engine) -> None:
    """Ensure schema tables exist (safe alongside Alembic migrations)."""
    Base.metadata.create_all(bind=engine)


def create_exam_session(
    session_factory: sessionmaker[Session],
    *,
    display_name: str,
    profile_id: str = "de-goethe-a2",
    kind: str = "exam",
    scenario_id: str | None = None,
    voice_seed: int | None = None,
    voice_assignment_json: str | None = None,
    card_assignment_json: str | None = None,
) -> str:
    """Insert a new in-progress exam or simulation session row and return its ID."""
    session_id = str(uuid4())
    with session_factory() as db:
        row = ExamSessionRow(
            id=session_id,
            profile_id=profile_id,
            kind=kind,
            scenario_id=scenario_id,
            display_name=display_name,
            started_at=utc_now(),
            ended_at=None,
            status="in_progress",
            voice_seed=voice_seed,
            voice_assignment_json=voice_assignment_json,
            card_assignment_json=card_assignment_json,
        )
        db.add(row)
        db.commit()
    return session_id


def get_user_set_last_used(
    session_factory: sessionmaker[Session],
    *,
    display_name: str,
    module: str,
    profile_id: str | None = None,
) -> dict[str, datetime]:
    """Return mapping of set_id -> latest completion timestamp for submitted attempts."""
    with session_factory() as db:
        stmt = select(AttemptRow.set_id, AttemptRow.finished_at, AttemptRow.started_at).where(
            AttemptRow.user_display_name == display_name,
            AttemptRow.module == module,
            AttemptRow.status == "submitted",
        )
        if profile_id is not None:
            stmt = stmt.where(AttemptRow.profile_id == profile_id)
        rows = db.execute(stmt).all()

    last_used: dict[str, datetime] = {}
    for set_id, finished_at, started_at in rows:
        ts = finished_at or started_at
        if ts is None:
            continue
        prev = last_used.get(set_id)
        if prev is None or ts > prev:
            last_used[set_id] = ts
    return last_used


def get_user_card_last_used(
    session_factory: sessionmaker[Session],
    *,
    display_name: str,
    profile_id: str | None = None,
) -> dict[str, dict[str, datetime]]:
    """Return mapping of part ('teil1'|'teil2'|'teil3') -> card_id -> latest used timestamp."""
    import json as _json

    with session_factory() as db:
        stmt = select(
            ExamSessionRow.card_assignment_json,
            ExamSessionRow.ended_at,
            ExamSessionRow.started_at,
        ).where(
            ExamSessionRow.display_name == display_name,
            ExamSessionRow.status == "completed",
            ExamSessionRow.card_assignment_json.is_not(None),
        )
        if profile_id is not None:
            stmt = stmt.where(ExamSessionRow.profile_id == profile_id)
        rows = db.execute(stmt).all()

    history: dict[str, dict[str, datetime]] = {
        "teil1": {},
        "teil2": {},
        "teil3": {},
    }
    for raw_json, ended_at, started_at in rows:
        if not raw_json:
            continue
        try:
            data = _json.loads(raw_json)
        except ValueError:
            continue
        ts = ended_at or started_at
        if ts is None or not isinstance(data, dict):
            continue
        for key in ("teil1", "teil2", "teil3"):
            cid = data.get(key)
            if isinstance(cid, str) and cid:
                prev = history[key].get(cid)
                if prev is None or ts > prev:
                    history[key][cid] = ts
    return history


def record_turn(
    session_factory: sessionmaker[Session],
    *,
    session_id: str,
    part: str,
    speaker: str,
    text: str,
    source: str,
) -> None:
    """Persist one transcript turn for an exam session."""
    with session_factory() as db:
        db.add(
            TurnRow(
                session_id=session_id,
                part=part,
                speaker=speaker,
                text=text,
                source=source,
                created_at=utc_now(),
            )
        )
        db.commit()


def save_report_and_finish_session(
    session_factory: sessionmaker[Session],
    *,
    session_id: str,
    report_json: str,
    status: str = "completed",
) -> None:
    """Persist the final JSON report and mark the exam session ended."""
    now = utc_now()
    with session_factory() as db:
        session_row = db.get(ExamSessionRow, session_id)
        if session_row is not None:
            session_row.status = status
            session_row.ended_at = now
        existing_report = db.get(ReportRow, session_id)
        if existing_report is None:
            db.add(ReportRow(session_id=session_id, json=report_json, created_at=now))
        else:
            existing_report.json = report_json
            existing_report.created_at = now
        db.commit()


def mark_session_ended(
    session_factory: sessionmaker[Session],
    *,
    session_id: str,
    status: str,
) -> None:
    """Mark an open session ended (e.g. abandoned on premature WS close)."""
    with session_factory() as db:
        session_row = db.get(ExamSessionRow, session_id)
        if session_row is not None and session_row.ended_at is None:
            session_row.status = status
            session_row.ended_at = utc_now()
            db.commit()


def list_user_sessions(
    session_factory: sessionmaker[Session],
    *,
    display_name: str,
    profile_id: str | None = None,
) -> list[dict[str, object]]:
    """Return past sessions for display_name ordered newest first."""
    with session_factory() as db:
        stmt = (
            select(ExamSessionRow, ReportRow.session_id)
            .outerjoin(ReportRow, ReportRow.session_id == ExamSessionRow.id)
            .where(
                ExamSessionRow.display_name == display_name,
                ExamSessionRow.kind == "exam",
            )
        )
        if profile_id is not None:
            stmt = stmt.where(ExamSessionRow.profile_id == profile_id)
        stmt = stmt.order_by(desc(ExamSessionRow.started_at))
        rows = db.execute(stmt).all()
        return [
            {
                "id": sess.id,
                "profile_id": sess.profile_id,
                "kind": sess.kind,
                "scenario_id": sess.scenario_id,
                "display_name": sess.display_name,
                "started_at": sess.started_at.isoformat(),
                "ended_at": sess.ended_at.isoformat() if sess.ended_at else None,
                "status": sess.status,
                "has_report": report_id is not None,
            }
            for sess, report_id in rows
        ]


def get_session_report_for_user(
    session_factory: sessionmaker[Session],
    *,
    session_id: str,
    display_name: str,
) -> dict[str, object] | None:
    """Return session metadata, persisted report JSON, and turns for the owning user."""
    with session_factory() as db:
        session_row = db.get(ExamSessionRow, session_id)
        if session_row is None or session_row.display_name != display_name:
            return None
        report_row = db.get(ReportRow, session_id)
        turns_stmt = (
            select(TurnRow)
            .where(TurnRow.session_id == session_id, TurnRow.source != "interim")
            .order_by(TurnRow.id)
        )
        turns = db.execute(turns_stmt).scalars().all()
        return {
            "session": {
                "id": session_row.id,
                "profile_id": session_row.profile_id,
                "kind": session_row.kind,
                "scenario_id": session_row.scenario_id,
                "display_name": session_row.display_name,
                "started_at": session_row.started_at.isoformat(),
                "ended_at": (
                    session_row.ended_at.isoformat() if session_row.ended_at else None
                ),
                "status": session_row.status,
            },
            "report_json": report_row.json if report_row else None,
            "turns": [
                {
                    "part": turn.part,
                    "speaker": turn.speaker,
                    "text": turn.text,
                    "source": turn.source,
                    "created_at": turn.created_at.isoformat(),
                }
                for turn in turns
            ],
        }


def get_user_overview(
    session_factory: sessionmaker[Session],
    *,
    display_name: str,
    profile_id: str | None = None,
) -> dict[str, object]:
    """Return lightweight per-skill attempt counts, speaking sessions, and mistake counts."""
    with session_factory() as db:
        speaking_stmt = select(ExamSessionRow.id).where(
            ExamSessionRow.display_name == display_name,
            ExamSessionRow.status == "completed",
            ExamSessionRow.kind == "exam",
        )
        if profile_id is not None:
            speaking_stmt = speaking_stmt.where(ExamSessionRow.profile_id == profile_id)
        speaking_completed = db.execute(speaking_stmt).scalars().all()

        sim_stmt = select(ExamSessionRow.id).where(
            ExamSessionRow.display_name == display_name,
            ExamSessionRow.status == "completed",
            ExamSessionRow.kind == "simulation",
        )
        if profile_id is not None:
            sim_stmt = sim_stmt.where(ExamSessionRow.profile_id == profile_id)
        simulations_completed = db.execute(sim_stmt).scalars().all()

        attempt_stmt = select(AttemptRow).where(
            AttemptRow.user_display_name == display_name,
            AttemptRow.status == "submitted",
        )
        if profile_id is not None:
            attempt_stmt = attempt_stmt.where(AttemptRow.profile_id == profile_id)
        attempts = (
            db.execute(attempt_stmt.order_by(desc(AttemptRow.finished_at)))
            .scalars()
            .all()
        )
        unreviewed_mistake_stmt = select(MistakeRow.id).where(
            MistakeRow.user_display_name == display_name,
            MistakeRow.reviewed_at.is_(None),
        )
        unreviewed_mistakes = db.execute(unreviewed_mistake_stmt).scalars().all()

        # Check for an unfinished attempt or mock exam to offer "Continue where you left off".
        open_mock_stmt = select(MockExamRow).where(
            MockExamRow.user_display_name == display_name,
            MockExamRow.finished_at.is_(None),
        )
        if profile_id is not None:
            open_mock_stmt = open_mock_stmt.where(MockExamRow.profile_id == profile_id)
        open_mock = (
            db.execute(open_mock_stmt.order_by(desc(MockExamRow.started_at)))
            .scalars()
            .first()
        )
        open_att_stmt = select(AttemptRow).where(
            AttemptRow.user_display_name == display_name,
            AttemptRow.status == "in_progress",
        )
        if profile_id is not None:
            open_att_stmt = open_att_stmt.where(AttemptRow.profile_id == profile_id)
        open_attempt = (
            db.execute(open_att_stmt.order_by(desc(AttemptRow.started_at)))
            .scalars()
            .first()
        )

    latest_scores: dict[str, float | None] = {
        "lesen": None,
        "hoeren": None,
        "schreiben": None,
    }
    counts: dict[str, int] = {
        "lesen": 0,
        "hoeren": 0,
        "schreiben": 0,
        "sprechen": len(speaking_completed),
        "simulations": len(simulations_completed),
    }
    last_score: dict[str, object] | None = None
    for row in attempts:
        counts[row.module] = counts.get(row.module, 0) + 1
        if row.module in latest_scores and latest_scores[row.module] is None:
            latest_scores[row.module] = row.scaled_score
        if last_score is None and row.scaled_score is not None:
            last_score = {
                "module": row.module,
                "score": row.scaled_score,
                "max_score": 25.0,
            }

    total_history = sum(counts.values())
    continue_session: dict[str, object] | None = None
    if open_mock is not None:
        continue_session = {
            "kind": "mock",
            "id": open_mock.id,
            "title": "Full mock exam (in progress)",
            "link": f"/mock/{open_mock.id}",
        }
    elif open_attempt is not None:
        continue_session = {
            "kind": open_attempt.module,
            "id": open_attempt.id,
            "title": f"{open_attempt.module.capitalize()} · {open_attempt.set_id}",
            "link": f"/{open_attempt.module}/{open_attempt.id}",
        }

    recommended_next: dict[str, object] | None = None
    if len(unreviewed_mistakes) > 0:
        recommended_next = {
            "kind": "mistakes",
            "title": f"Review {len(unreviewed_mistakes)} mistake{'s' if len(unreviewed_mistakes) == 1 else ''}",
            "description": "Revisit missed items from recent practice sessions.",
            "link": "/dashboard",
        }
    else:
        weakest_mod = min(
            ("lesen", "hoeren", "schreiben", "sprechen"),
            key=lambda m: (
                latest_scores[m] if m in latest_scores and latest_scores[m] is not None else -1.0,
                counts.get(m, 0),
            ),
        )
        recommended_next = {
            "kind": "module",
            "module": weakest_mod,
            "title": f"Practise {weakest_mod}",
            "description": "Try a fresh practice set to build steady progress.",
            "link": "/sprechen" if weakest_mod == "sprechen" else "/",
        }

    return {
        "completed_counts": counts,
        "latest_scaled_scores": latest_scores,
        "unreviewed_mistakes": len(unreviewed_mistakes),
        "has_history": total_history > 0 or continue_session is not None,
        "continue_session": continue_session,
        "last_score": last_score,
        "recommended_next": recommended_next,
    }


def list_user_exams(
    session_factory: sessionmaker[Session],
    *,
    user_id: str,
    default_profile_id: str,
) -> list[dict[str, object]]:
    """Return enrolled exams for user_id, auto-enrolling default_profile_id if none exist."""
    with session_factory() as db:
        rows = (
            db.execute(
                select(UserExamRow)
                .where(UserExamRow.user_id == user_id)
                .order_by(UserExamRow.enrolled_at, UserExamRow.id)
            )
            .scalars()
            .all()
        )
        if not rows:
            first = UserExamRow(
                user_id=user_id,
                profile_id=default_profile_id,
                enrolled_at=utc_now(),
                is_active=True,
            )
            db.add(first)
            db.commit()
            rows = [first]
        elif not any(r.is_active for r in rows):
            rows[0].is_active = True
            db.commit()
        return [
            {
                "profile_id": r.profile_id,
                "enrolled_at": r.enrolled_at.isoformat(),
                "is_active": bool(r.is_active),
            }
            for r in rows
        ]


def enroll_user_exam(
    session_factory: sessionmaker[Session],
    *,
    user_id: str,
    profile_id: str,
    set_active: bool = True,
    default_profile_id: str = "de-goethe-a2",
) -> list[dict[str, object]]:
    """Enroll user_id in profile_id (idempotent) and optionally switch it active."""
    with session_factory() as db:
        rows = (
            db.execute(select(UserExamRow).where(UserExamRow.user_id == user_id))
            .scalars()
            .all()
        )
        target = next((r for r in rows if r.profile_id == profile_id), None)
        if target is None:
            target = UserExamRow(
                user_id=user_id,
                profile_id=profile_id,
                enrolled_at=utc_now(),
                is_active=set_active or not rows,
            )
            db.add(target)
            rows.append(target)
        if set_active:
            for r in rows:
                r.is_active = r.profile_id == profile_id
        db.commit()
    return list_user_exams(
        session_factory, user_id=user_id, default_profile_id=default_profile_id
    )


def set_active_user_exam(
    session_factory: sessionmaker[Session],
    *,
    user_id: str,
    profile_id: str,
    default_profile_id: str = "de-goethe-a2",
) -> list[dict[str, object]]:
    """Switch the active exam profile for user_id (enrolling first if absent)."""
    return enroll_user_exam(
        session_factory,
        user_id=user_id,
        profile_id=profile_id,
        set_active=True,
        default_profile_id=default_profile_id,
    )


def remove_user_exam(
    session_factory: sessionmaker[Session],
    *,
    user_id: str,
    profile_id: str,
    default_profile_id: str = "de-goethe-a2",
) -> list[dict[str, object]]:
    """Remove an enrolled exam profile (keeps at least one active profile)."""
    with session_factory() as db:
        rows = (
            db.execute(
                select(UserExamRow)
                .where(UserExamRow.user_id == user_id)
                .order_by(UserExamRow.enrolled_at, UserExamRow.id)
            )
            .scalars()
            .all()
        )
        if len(rows) <= 1:
            raise ValueError("You must keep at least one enrolled exam profile.")
        target = next((r for r in rows if r.profile_id == profile_id), None)
        if target is None:
            raise FileNotFoundError(f"Not enrolled in '{profile_id}'.")
        was_active = bool(target.is_active)
        db.delete(target)
        db.flush()
        remaining = [r for r in rows if r.profile_id != profile_id]
        if was_active and remaining:
            remaining[0].is_active = True
        db.commit()
    return list_user_exams(
        session_factory, user_id=user_id, default_profile_id=default_profile_id
    )
