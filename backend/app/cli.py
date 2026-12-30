"""Owner-only CLI for managing user accounts and roles.

Usage (from backend/):
    python -m app.cli list-users
    python -m app.cli set-owner <username>
    python -m app.cli reset-password <username>
"""

import argparse
import getpass
import sys

from sqlalchemy import select

from app.auth import hash_password, revoke_all_user_sessions, validate_password
from app.config import get_settings
from app.db import UserRow, create_db_engine, create_session_factory, init_db


def _get_db_factory():
    cfg = get_settings()
    engine = create_db_engine(cfg.database_url)
    init_db(engine)
    return create_session_factory(engine)


def cmd_list_users() -> int:
    db_factory = _get_db_factory()
    with db_factory() as db:
        rows = db.execute(select(UserRow).order_by(UserRow.created_at)).scalars().all()
    if not rows:
        print("No users found.")
        return 0
    print(f"{'USERNAME':<24} {'DISPLAY NAME':<24} {'ROLE':<8} {'NEEDS_PW':<9} {'LAST LOGIN'}")
    for row in rows:
        last = row.last_login_at.isoformat() if row.last_login_at else "—"
        print(
            f"{row.username:<24} {row.display_name:<24} {row.role:<8} "
            f"{str(bool(row.needs_password)):<9} {last}"
        )
    return 0


def cmd_set_owner(username: str) -> int:
    db_factory = _get_db_factory()
    target = username.strip().lower()
    with db_factory() as db:
        row = db.execute(
            select(UserRow).where(UserRow.username_lower == target)
        ).scalar_one_or_none()
        if row is None:
            print(f"ERROR: User '{username}' not found.", file=sys.stderr)
            return 1
        row.role = "owner"
        db.commit()
    print(f"Updated '{row.username}' role to 'owner'.")
    return 0


def cmd_reset_password(username: str) -> int:
    db_factory = _get_db_factory()
    target = username.strip().lower()
    with db_factory() as db:
        row = db.execute(
            select(UserRow).where(UserRow.username_lower == target)
        ).scalar_one_or_none()
        if row is None:
            print(f"ERROR: User '{username}' not found.", file=sys.stderr)
            return 1
        uid = row.id
        uname = row.username

    pw1 = getpass.getpass(f"New password for {uname}: ")
    pw2 = getpass.getpass("Confirm new password: ")
    if pw1 != pw2:
        print("ERROR: Passwords do not match.", file=sys.stderr)
        return 1
    ok, msg = validate_password(pw1, uname)
    if not ok:
        print(f"ERROR: {msg}", file=sys.stderr)
        return 1

    hashed = hash_password(pw1)
    with db_factory() as db:
        row = db.get(UserRow, uid)
        if row is not None:
            row.password_hash = hashed
            row.needs_password = False
            db.commit()
    revoke_all_user_sessions(db_factory, user_id=uid)
    print(f"Password reset for '{uname}'. All prior sessions invalidated.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list-users", help="List registered users (no hashes or codes)")
    p_owner = sub.add_parser("set-owner", help="Promote an existing user to owner")
    p_owner.add_argument("username")
    p_reset = sub.add_parser("reset-password", help="Reset a user's password via hidden prompt")
    p_reset.add_argument("username")

    args = parser.parse_args(argv)
    if args.command == "list-users":
        return cmd_list_users()
    if args.command == "set-owner":
        return cmd_set_owner(args.username)
    if args.command == "reset-password":
        return cmd_reset_password(args.username)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
