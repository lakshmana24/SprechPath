"""Normalize existing naive timestamp strings as timezone-aware UTC.

Revision ID: 0012_utc_timestamps
Revises: 0011_accounts
Create Date: 2026-12-30
"""

from datetime import datetime, timezone
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0012_utc_timestamps"
down_revision: Union[str, Sequence[str], None] = "0011_accounts"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_TABLES_AND_COLS = (
    ("sessions", ("started_at", "ended_at")),
    ("turns", ("created_at",)),
    ("attempts", ("started_at", "finished_at")),
    ("mistakes", ("created_at", "reviewed_at")),
    ("mock_exams", ("started_at", "finished_at")),
    ("user_exams", ("enrolled_at",)),
    ("users", ("terms_accepted_at", "created_at", "last_login_at")),
    ("auth_sessions", ("created_at", "last_seen_at", "expires_at", "revoked_at")),
)


def _normalize_iso_utc(raw: object) -> str | None:
    if raw is None:
        return None
    if isinstance(raw, datetime):
        dt = raw if raw.tzinfo is not None else raw.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    if isinstance(raw, str):
        text_val = raw.strip()
        if not text_val:
            return None
        try:
            dt = datetime.fromisoformat(text_val.replace("Z", "+00:00"))
        except ValueError:
            return text_val
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    return None


def upgrade() -> None:
    """Treat existing naive timestamps as UTC and rewrite them with explicit +00:00 offset."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    for table_name, cols in _TABLES_AND_COLS:
        if table_name not in existing_tables:
            continue
        table_cols = {c["name"] for c in inspector.get_columns(table_name)}
        if "id" not in table_cols:
            continue
        for col in cols:
            if col not in table_cols:
                continue
            rows = bind.execute(
                sa.text(f"SELECT id, {col} FROM {table_name} WHERE {col} IS NOT NULL")
            ).fetchall()
            for row_id, raw_val in rows:
                normalized = _normalize_iso_utc(raw_val)
                if normalized is not None and normalized != raw_val:
                    bind.execute(
                        sa.text(f"UPDATE {table_name} SET {col} = :val WHERE id = :id"),
                        {"val": normalized, "id": row_id},
                    )


def downgrade() -> None:
    """No-op: UTC-normalized timestamps remain valid ISO 8601 values."""
