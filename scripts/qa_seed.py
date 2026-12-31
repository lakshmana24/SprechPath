"""Seed isolated QA test database, accounts, and temp QA simulation draft.

Usage (from repo root or backend/):
    DATABASE_URL=sqlite:///./rumzhi_test.db python scripts/qa_seed.py
"""

import json
import os
from pathlib import Path
import secrets
import shutil
import sys
from uuid import uuid4

_REPO_ROOT = Path(__file__).resolve().parents[1]
_BACKEND_DIR = _REPO_ROOT / "backend"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from sqlalchemy import select  # noqa: E402

from app.auth import hash_password  # noqa: E402
from app.config import Settings  # noqa: E402
from app.db import (  # noqa: E402
    UserRow,
    create_db_engine,
    create_session_factory,
    enroll_user_exam,
    utc_now,
)


def _gen_password() -> str:
    return f"Qa!{secrets.token_urlsafe(14)}9"


def main() -> int:
    db_url = os.environ.get("DATABASE_URL", "sqlite:///./rumzhi_test.db")
    if "rumzhi.db" in db_url or "sprechpath.db" in db_url:
        sys.stderr.write("REFUSING to seed against real database!\n")
        return 1

    cfg = Settings(
        app_env="dev",
        database_url=db_url,
        fake_providers=True,
        allow_unapproved_content=False,
    )

    alembic_cfg = Config(str(_BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(_BACKEND_DIR / "alembic"))
    engine = create_db_engine(cfg.database_url)
    alembic_cfg.set_main_option("sqlalchemy.url", str(engine.url).replace("%", "%%"))
    command.upgrade(alembic_cfg, "head")

    db_factory = create_session_factory(engine)
    accounts = [
        ("qa_owner", "QA Owner", "owner", "avatar-01", "UTC"),
        ("qa_user1", "QA User One", "user", "avatar-02", "UTC"),
        ("qa_user2", "QA User Two", "user", "avatar-03", "UTC"),
    ]
    creds: list[tuple[str, str, str]] = []
    now = utc_now()

    with db_factory() as db:
        for username, display_name, role, avatar_id, tz in accounts:
            pw = _gen_password()
            existing = db.execute(
                select(UserRow).where(UserRow.username_lower == username.lower())
            ).scalar_one_or_none()
            if existing is None:
                db.add(
                    UserRow(
                        id=str(uuid4()),
                        username=username,
                        username_lower=username.lower(),
                        password_hash=hash_password(pw),
                        needs_password=False,
                        display_name=display_name,
                        avatar_id=avatar_id,
                        timezone=tz,
                        role=role,
                        terms_version_accepted=cfg.terms_version,
                        terms_accepted_at=now,
                        age_confirmed=True,
                        created_at=now,
                    )
                )
            else:
                existing.password_hash = hash_password(pw)
                existing.role = role
                existing.terms_version_accepted = cfg.terms_version
                existing.age_confirmed = True
            creds.append((username, role, pw))
        db.commit()

    for _, display_name, _, _, _ in accounts:
        enroll_user_exam(
            db_factory,
            user_id=display_name,
            profile_id="de-goethe-a2",
            set_active=True,
        )
    engine.dispose()

    # Copy profiles to gitignored docs/testing/qa_profiles and add qa-test-scenario draft
    qa_profiles = _REPO_ROOT / "docs" / "testing" / "qa_profiles"
    if qa_profiles.exists():
        shutil.rmtree(qa_profiles)
    shutil.copytree(_BACKEND_DIR / "content" / "profiles", qa_profiles)

    sim_dir = qa_profiles / "de-goethe-a2" / "simulations"
    qa_scenario = {
        "id": "qa-test-scenario",
        "title": "QA Test Scenario: Café Order",
        "category": "Daily life",
        "setting": "You are at a local café ordering a coffee and cake.",
        "persona": {
            "role": "Barista (formal)",
            "register": "Sie",
            "names_female": ["Sabine"],
            "names_male": ["Stefan"],
            "names_neutral": ["Alex"],
        },
        "learner_role": "Customer",
        "goals": [
            {"id": "greet", "label": "Greet politely", "hint_keywords": ["hallo", "guten"]},
            {"id": "order", "label": "Order a drink", "hint_keywords": ["kaffee", "tee"]},
            {"id": "pay", "label": "Ask to pay", "hint_keywords": ["zahlen", "bitte"]},
        ],
        "opening_line": "Guten Tag! Was möchten Sie bestellen?",
        "max_learner_turns": 10,
        "hint_phrases": [
            "Guten Tag, einen Kaffee bitte. — Good day, a coffee please.",
            "Haben Sie auch Kuchen? — Do you also have cake?",
            "Was kostet das zusammen? — How much is that together?",
            "Ich möchte bitte mit Karte zahlen. — I would like to pay by card.",
            "Vielen Dank! — Thank you very much!",
        ],
        "estimated_minutes": 4,
        "difficulty": "A2",
        "status": "machine_checked",
    }
    (sim_dir / "qa-test-scenario.json").write_text(
        json.dumps(qa_scenario, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    testing_dir = _REPO_ROOT / "docs" / "testing"
    testing_dir.mkdir(parents=True, exist_ok=True)
    (testing_dir / "evidence").mkdir(parents=True, exist_ok=True)
    lines = [
        "# QA Test Accounts (Local Only — Gitignored)",
        "",
        f"Test DB: `{db_url}`",
        "Registration code: `qa-reg-code-1`",
        "",
        "| Username | Role | Password |",
        "| --- | --- | --- |",
    ]
    for username, role, pw in creds:
        lines.append(f"| `{username}` | `{role}` | `{pw}` |")
    (testing_dir / "test_accounts.local.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    print(f"Seeded {len(creds)} QA accounts and qa_profiles cleanly.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
