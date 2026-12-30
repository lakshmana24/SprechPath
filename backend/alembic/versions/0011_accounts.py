"""Add users and auth_sessions tables and migrate existing display-name users.

Revision ID: 0011_accounts
Revises: 0010_user_exams
Create Date: 2026-12-30
"""

from datetime import datetime, timezone
import re
from typing import Sequence, Union
from uuid import uuid4

from alembic import op
import sqlalchemy as sa

revision: str = "0011_accounts"
down_revision: Union[str, Sequence[str], None] = "0010_user_exams"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _slugify_username(display_name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", display_name.strip().lower()).strip("-")
    if not slug:
        slug = "user"
    return slug[:32]


def upgrade() -> None:
    """Create users/auth_sessions, add user_id columns, and migrate display-name rows."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "users" not in existing_tables:
        op.create_table(
            "users",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("username", sa.String(length=40), nullable=False),
            sa.Column("username_lower", sa.String(length=40), nullable=False),
            sa.Column("password_hash", sa.Text(), nullable=False, server_default=""),
            sa.Column(
                "needs_password",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("false"),
            ),
            sa.Column("display_name", sa.String(length=64), nullable=False),
            sa.Column(
                "avatar_id",
                sa.String(length=32),
                nullable=False,
                server_default="avatar-01",
            ),
            sa.Column(
                "timezone",
                sa.String(length=64),
                nullable=False,
                server_default="UTC",
            ),
            sa.Column(
                "role",
                sa.String(length=16),
                nullable=False,
                server_default="user",
            ),
            sa.Column("terms_version_accepted", sa.String(length=16), nullable=True),
            sa.Column("terms_accepted_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column(
                "age_confirmed",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("false"),
            ),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
            sa.CheckConstraint("role IN ('owner', 'user')", name="ck_users_role"),
            sa.UniqueConstraint("username_lower", name="uq_users_username_lower"),
        )
        op.create_index("ix_users_username_lower", "users", ["username_lower"])

    if "auth_sessions" not in existing_tables:
        op.create_table(
            "auth_sessions",
            sa.Column("id", sa.String(length=64), primary_key=True),
            sa.Column(
                "user_id",
                sa.String(length=36),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_auth_sessions_user_id", "auth_sessions", ["user_id"])

    # Add nullable user_id column to existing result tables if absent.
    for table_name in ("sessions", "attempts", "mistakes", "mock_exams"):
        cols = {c["name"] for c in inspector.get_columns(table_name)}
        if "user_id" not in cols:
            with op.batch_alter_table(table_name) as batch:
                batch.add_column(sa.Column("user_id", sa.String(length=36), nullable=True))
                batch.create_index(f"ix_{table_name}_user_id", ["user_id"])

    # Migrate existing distinct display names into users marked needs_password=True.
    names: set[str] = set()
    for table_name, col_name in (
        ("sessions", "display_name"),
        ("attempts", "user_display_name"),
        ("mistakes", "user_display_name"),
        ("mock_exams", "user_display_name"),
    ):
        rows = bind.execute(sa.text(f"SELECT DISTINCT {col_name} FROM {table_name}")).fetchall()
        for (val,) in rows:
            if isinstance(val, str) and val.strip():
                names.add(val.strip())

    existing_usernames: set[str] = {
        r[0]
        for r in bind.execute(sa.text("SELECT username_lower FROM users")).fetchall()
    }
    now = datetime.now(timezone.utc).isoformat()
    name_to_uid: dict[str, str] = {}

    # Reuse any already-migrated users by display_name.
    for uid, dname in bind.execute(sa.text("SELECT id, display_name FROM users")).fetchall():
        if isinstance(dname, str) and dname.strip():
            name_to_uid[dname.strip()] = uid

    for dname in sorted(names):
        if dname in name_to_uid:
            continue
        base = _slugify_username(dname)
        candidate = base
        counter = 2
        while candidate in existing_usernames:
            suffix = f"-{counter}"
            candidate = f"{base[: 40 - len(suffix)]}{suffix}"
            counter += 1
        existing_usernames.add(candidate)
        uid = str(uuid4())
        name_to_uid[dname] = uid
        bind.execute(
            sa.text(
                "INSERT INTO users "
                "(id, username, username_lower, password_hash, needs_password, display_name, "
                "avatar_id, timezone, role, age_confirmed, created_at) "
                "VALUES (:id, :u, :ul, '', :np, :dn, 'avatar-01', 'UTC', 'user', :ac, :ca)"
            ),
            {
                "id": uid,
                "u": candidate,
                "ul": candidate,
                "np": True,
                "dn": dname,
                "ac": False,
                "ca": now,
            },
        )

    for dname, uid in name_to_uid.items():
        for table_name, col_name in (
            ("sessions", "display_name"),
            ("attempts", "user_display_name"),
            ("mistakes", "user_display_name"),
            ("mock_exams", "user_display_name"),
        ):
            bind.execute(
                sa.text(
                    f"UPDATE {table_name} SET user_id = :uid "
                    f"WHERE {col_name} = :dn AND user_id IS NULL"
                ),
                {"uid": uid, "dn": dname},
            )
        bind.execute(
            sa.text(
                "UPDATE user_exams SET user_id = :uid WHERE user_id = :dn"
            ),
            {"uid": uid, "dn": dname},
        )


def downgrade() -> None:
    """Drop auth_sessions, users, and user_id columns."""
    inspector = sa.inspect(op.get_bind())
    for table_name in ("mock_exams", "mistakes", "attempts", "sessions"):
        cols = {c["name"] for c in inspector.get_columns(table_name)}
        if "user_id" in cols:
            with op.batch_alter_table(table_name) as batch:
                batch.drop_index(f"ix_{table_name}_user_id")
                batch.drop_column("user_id")

    tables = set(inspector.get_table_names())
    if "auth_sessions" in tables:
        op.drop_index("ix_auth_sessions_user_id", table_name="auth_sessions")
        op.drop_table("auth_sessions")
    if "users" in tables:
        op.drop_index("ix_users_username_lower", table_name="users")
        op.drop_table("users")
