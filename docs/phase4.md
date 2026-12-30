# Phase 4 — Neutrality, Single-Source Profiles, Accounts, Navigation, Time & Owner Review

Phase 4 (`M30`–`M37`) generalizes Rumzhi into a multi-profile, account-based practice platform with strict owner review gating, UTC/timezone time handling, and updated navigation and pages.

## Summary of Milestones

- **M30 — Neutrality audit & guard:** Produced [neutrality_audit.md](neutrality_audit.md), neutralised generic identifiers/copy/comments across the repository, added 1-line historical notices to [phase2.md](phase2.md) and [phase3.md](phase3.md), rewrote [README.md](../README.md) from scratch, and added `scripts/check_neutral.py` (run inside `pytest` via `backend/tests/test_neutrality.py`).
- **M31 — Single-source exam profiles:** Converted profile loader into `backend/app/profiles/{__init__,schema,scoring}.py` with the `ProfileScorer` protocol (`DefaultProfileScorer`, `register_profile_scorer`, `get_profile_scorer`), extended `profile.json` schema (`provider_name`, `disclaimer_text`, `mock_exam`, `scoring.rubric_reference`, `voices.default_voices`, module metadata), added Alembic migration `0010_user_exams.py` and `/api/user/exams` endpoints, and drove UI titles, chips, modules, and disclaimers from the active profile.
- **M32 — Accounts (username & password):** Added `argon2-cffi` (Argon2id hashing), `users` and `auth_sessions` tables (no email, photo upload, or occupation), constant-time `REGISTRATION_CODES`, per-IP & per-username rate limiting, 30-day sliding httpOnly server sessions, `TERMS_VERSION` re-acceptance, CLI (`list-users`, `set-owner`, `reset-password`), production default-secret startup guard, migration `0011_accounts.py` for existing display-name users, 12 original preset geometric SVG avatars, onboarding UI, and `/terms`.
- **M33 — App shell & navigation:** Installed `@radix-ui/react-dropdown-menu`. Updated top bar (`Home`, `Mock Exams`, `Simulations`, `Community [Soon]`, `About` left; enrolled-exam switcher dropdown + Radix avatar menu right), moved theme toggle to Preferences, added footer links (`About`, `Privacy`, `Terms`, `Licences`), fixed the Select chevron flex specificity bug, made the `rumழி` loading splash non-blocking (~1s once per full load, disableable via flag), and replaced user-facing `"Lobby"` strings with `"Home"`.
- **M34 — Pages:** Revised `Home` (conditional greeting, progress strip, Continue/Recommended cards, module cards opening a Radix `Dialog` for practice mode only, removed per-card Set/Mode controls, pink speaking notice, snapshot card, and `"Past speaking reports"`), `Mock Exams` (separated Full Mock vs Single Module timed exam rules), `Simulations` (English settings/role labels, `"target — English"` hint phrases, `"Environment"` / `"Coming soon"` card; kept all unapproved), `Dashboard` (`Active exam` vs `All exams` activity-only toggle, speaking estimate tooltip, removed `"Formula: ..."`, enabled retry or clean empty state), `History` (`All exams` scope filter), `About` (dynamic profile modules, `"Built by Lakshmana Kannan"` + GitHub/LinkedIn, removed tech stack list & 18+ notice), and full `Profile`, `Preferences`, `Privacy`, and `Licences` pages. Added `PATCH /api/user/profile`, `GET /api/progress/all`, and `profile=all` on `GET /api/history`.
- **M35 — Time handling:** Added `backend/app/time_utils.py` (`to_utc_iso` returning ISO-8601 `Z`, `compute_timezone_streak`, `compute_duration_seconds`), Alembic migration `0012_utc_timestamps.py` normalizing naive timestamps as UTC, server-side mock duration summing module durations excluding break screens, timezone-aware streaks & weekly rhythm, and `frontend/src/lib/time.ts` converting timestamps into the user's saved timezone.
- **M36 — Content status & owner review:** Added `approved_at` / `approved_by` fields to `SimulationScenario`, hid drafts/unapproved scenarios from non-owner API responses, added owner-only `POST /api/owner/simulations/{scenario_id}/approve` recording UTC timestamp and username, and surfaced the `Approve` button strictly to owners in `SimulationsPage`.
- **M37 — Tests, docs & roadmap:** Extended backend/unit/E2E+Axe test suites across all new flows and pages, authored this summary and [roadmap.md](roadmap.md), verified `scripts/check_neutral.py`, and updated [README.md](../README.md).

## Architecture Overview

### Exam Profiles
- All exam definitions live under `backend/content/profiles/<profile_id>/` and are indexed in `backend/content/catalog.json`.
- `backend/app/profiles/schema.py` defines the profile schema; `scoring.py` defines the `ProfileScorer` interface so generic routes never hardcode exam-specific scaling or pass rules.
- `user_exams` stores multi-exam enrolment per user with exactly one active profile.

### Accounts & Authorization
- Passwords hashed with Argon2id (10–128 chars, no composition rules, cannot equal username).
- Sessions store SHA-256 hashes of opaque tokens in `auth_sessions` with 30-day sliding expiry and server-side revocation on logout/password reset.
- Owner role is granted solely via `python -m app.cli set-owner <username>`.

### Time Handling
- All timestamps persisted as UTC and returned as ISO-8601 strings ending in `Z`.
- Client displays timestamps using the user's saved IANA timezone (`users.timezone`), editable in Profile and Preferences.
- Exam durations are computed on the server from start to submit; full-mock duration sums module durations, excluding break screens.

### Content Review Gate
- Existing approved content stays approved; drafted simulation scenarios stay unapproved (`machine_checked` / `draft`) until explicitly approved by the owner.
- Non-owner users cannot list, read, or launch unapproved simulation scenarios via API.

## Verification & Open Items

- **Final Phase 4 verification results:**
  - Backend `pytest` (including `test_neutrality.py` / `scripts/check_neutral.py`): `102/102` passed (0 neutrality violations).
  - Frontend `typecheck` (`tsc -b --noEmit`): `0` errors.
  - Frontend `lint` (`eslint .`): `0` errors, `0` warnings.
  - Frontend `vitest` (`vitest run src`): `10/10` passed (`4` files).
  - Frontend `build` (`tsc -b && vite build`): passed with zero warnings (`index` chunk `491.55 kB` / gzip `151.82 kB`; `AccountAndLegalPages` lazy-loaded at `9.91 kB`).
  - Playwright E2E + Axe (light & dark): `11/11` passed (`9/11` on first pass + `2/2` after scoping `Schreiben`/`Sprechen` button selectors to `main` to avoid matching the header account menu button).
- **Open items:**
  - `MistakeRow` does not yet carry a `profile_id` column (mistake counts in `overview` and `all-exams` activity are currently user-scoped / attributed to the active exam).
  - Legal draft pages (`/privacy`, `/terms`, `/licences`) carry `// Draft for owner review` comments for final owner review.
  - All content batches and the 12 simulation scenarios remain unapproved pending owner review.
