# Master Prompt, Phase 4: Neutrality, Single-Source Profiles, Accounts, Navigation, Time, Owner Review

You are working in the existing Rumzhi repository (frontend React 19 + Vite + TypeScript + Tailwind v4 with Radix UI; backend FastAPI + SQLAlchemy + Alembic + SQLite). Phase 3 screens (home, mock exams, simulations, dashboard, history, community, about, exam selection) already exist. This prompt revises them and adds accounts, profile-driven content and time handling. Do not redo finished work. Read the code first, then change only what is described.

## 0. Product definition (applies to every file you touch)

Rumzhi is a practice platform for language exams and everyday language use. It is NOT specific to one language, one exam or one level. A user can enrol in several exams, but one is active at a time. The active exam profile decides the modules and their names, mock exams, simulations, content, scoring and wording. German with the Goethe-Zertifikat A2 is the first available profile, not the definition of the product.

## 1. Rules

- Work in milestones M30 to M37 in order. After each milestone: run typecheck, lint, vitest, backend tests, build, and the Playwright + axe suite (light and dark); commit; then STOP and report: what changed, files touched, test results, anything uncertain. Wait for my "continue".
- Free tier only, no credit card, no paid service, no email service, no third-party analytics or font CDN. New dependencies are allowed only where this prompt names them; list any other dependency you want and wait for approval.
- You never approve content. Content status "approved" is set only by me (the owner) through the owner review action in the app.
- The origin or meaning of the name Rumzhi is never explained anywhere (code, README, docs, commits, UI). No dedication or story. Use "Rumzhi" in code, repo and page titles; the stylised wordmark is used only as the logo.
- Do not describe the product as exam-provider-affiliated. Keep the practice-estimate and non-affiliation notices, but make the provider name come from the active profile.
- Never use the words student, beginner or learner to describe me in any file. Use "users" for the product's users.
- Keep all existing tests passing, or update them with a stated reason. Do not delete tests to make them pass.
- Accessibility stays at axe AA in light and dark. Honour reduced-motion.

## M30: Make the repository neutral (comments, docs, identifiers, README)

Goal: nothing outside a profile package or profile content mentions Goethe, German, Lesen/Hören/Schreiben/Sprechen or A2 as if they were the product.

- Run a repository-wide search (case-insensitive) for: goethe, german, deutsch, lesen, hören/hoeren, schreiben, sprechen, telc, a2, sprechpath, speaking-only wording. Produce `docs/neutrality_audit.md` listing every hit with a classification: (a) profile data or profile-specific logic (allowed, must live under the profile package or profile content), (b) generic code, comment, docstring, test name or string (must be neutralised), (c) documentation.
- Neutralise all (b) and (c) hits: comments, docstrings, log messages, variable and function names, test names, UI strings, error messages, package metadata, scripts. Use neutral terms such as exam profile, module, practice session, speaking module, target language. Do not rename database columns or tables destructively; if a rename is needed, use an Alembic migration with data preserved.
- Rewrite `README.md` from scratch: what Rumzhi is (the definition in section 0), features (exam modules, mock exams, simulations, progress), the profile concept, tech stack and setup, how to run tests, project status. German Goethe A2 appears only as the first available profile, as an example. Remove any speaking-only or SprechPath wording. No origin story.
- `docs/phase2.md` and `docs/phase3.md` are historical records: add one line at the top of each saying they describe the first profile at that time; do not rewrite them.
- Add a guard: `scripts/check_neutral.py` (or a vitest/pytest test) that fails when the forbidden terms appear outside an allowlist (`backend/content/profiles/**`, `backend/app/profiles/**`, profile-specific tests and fixtures, `docs/phase*.md`, `docs/neutrality_audit.md`). Run it in the normal test command.

## M31: Exam profile is the single source of truth

- Define (or extend) the profile schema and keep it in versioned profile files: id; language (code, display name); exam name; level; provider name (for the non-affiliation notice); list of modules, each with id, display name, optional native term, type (reading, listening, writing, speaking), duration, points, item counts, allowed modes; mock exam structure (module order, breaks, pass rules, scaling); scoring and rubric references; simulations directory; default voices per language; disclaimer text.
- Every user-facing exam detail must come from the active profile: hero chip, module names and descriptions, mock exam page (pass rule, points, durations), dashboard titles, About module list, footer disclaimer, page titles where they name an exam.
- Move scoring, scaling and pass logic that is specific to one exam behind a common interface implemented inside that profile's package. Generic code calls the interface only. Preserve current behaviour and keep the existing scoring tests passing.
- Users can be enrolled in several profiles (`user_exams` table: `user_id`, `profile_id`, `enrolled_at`, `is_active`). Exactly one is active. Home, Mock Exams, Simulations, Dashboard and History all read the active profile. Ensure every result table carries `profile_id` (existing migration); backfill if any gap.
- Module display names follow the profile: the German profile keeps Lesen, Hören, Schreiben, Sprechen; another profile shows its own names. Fallback to generic English names if a profile gives none.
- The catalog lists available and coming-soon profiles. Coming-soon entries are disabled in every selector.

## M32: Accounts (username and password)

Dependencies allowed: `argon2-cffi` on the backend. If it will not install, stop and report; do not silently fall back.

- Tables: `users` (`id`, `username` unique case-insensitively, `password_hash`, `display_name`, `avatar_id`, `timezone`, `role`: `owner` or `user`, `terms_version_accepted`, `terms_accepted_at`, `age_confirmed`, `created_at`, `last_login_at`) and sessions (or signed-cookie equivalent). No email column. No photo upload. No occupation.
- Registration needs a registration code from `REGISTRATION_CODES` (comma list in env, compared in constant time, never logged, rate-limited). Users who register without a valid code get a generic error.
- First-time onboarding (shown once, after registering): username, password with confirmation, display name, languages and exams to enrol in (from the catalog; coming-soon options disabled; choose which is active), an avatar from 12 original preset SVG avatars that you create (abstract or geometric, no third-party artwork), and one checkbox: "I am 18 or older and agree to the Terms" with a link to `/terms`. Save the browser timezone silently (`Intl.DateTimeFormat().resolvedOptions().timeZone`).
- Passwords: Argon2id; minimum length 10, maximum 128, no composition rules, reject password equal to username; generic login errors; limit login attempts per username and per IP; never log passwords or hashes.
- Sessions: httpOnly cookie, SameSite=Lax, Secure when not on localhost, sliding expiry of 30 days. Logout invalidates the session server-side. Users are not asked for terms or age again after the first acceptance; ask again only when `TERMS_VERSION` increases.
- Owner role: set only by CLI: `python -m app.cli set-owner <username>`, `python -m app.cli reset-password <username>` (hidden prompt for the new password), `python -m app.cli list-users`. There is no email reset. The login page says "Forgot your password? Ask the owner to reset it."
- Migration of existing display-name users: an Alembic migration creates a user row for each existing display name (username is the slugified display name; unique), marked `needs_password`, keeping all their sessions, results and history linked to the new user id. The owner sets their first password with `reset-password`. Test this with a seeded database.
- In production mode, refuse to start if `SECRET_KEY` is the default or `REGISTRATION_CODES` still has the default sample values.
- Update the privacy text to match: stored = username, display name, avatar choice, timezone, hashed password, answers and scores, speaking transcripts and feedback, preferences; not stored = raw audio, email addresses, third-party analytics or ads.
- Tests: registration, onboarding, unique username (case-insensitive), wrong password, rate limiting, session expiry, logout, migration, owner-only endpoints.

## M33: App shell and navigation

- Top bar left: wordmark (keep the current wordmark spec) then links: Home, Mock Exams, Simulations, Community (with a "Soon" badge), About. Right side: exam switcher and avatar menu.
- Exam switcher: a dropdown showing the active exam (for example language and exam name) and listing the user's enrolled exams plus an "Add exam" item that opens the catalog (coming-soon entries disabled). Switching changes Home, Mock Exams, Simulations, Dashboard and History immediately. Also show a small context chip with the active exam in the header of Home, Mock Exams and Simulations.
- Avatar menu (use Radix DropdownMenu; this is the one extra package allowed: `@radix-ui/react-dropdown-menu`): shows avatar and display name, then Profile, Dashboard, History, Preferences, Sign out.
- Remove the theme toggle from the top bar. Theme lives only in Preferences.
- Fix the Select layout bug: the chevron currently wraps under the text; it must sit at the right edge, vertically centred, in every Select.
- Footer: disclaimer text from the active profile (practice estimate, not an official result, not affiliated with the provider), the tagline "For exams and everyday", and links: About, Privacy, Terms, Licences.
- Logo animation plays on every full page load and refresh, lasts about one second, does not block interaction, does not replay on in-app route changes, is skipped for reduced-motion, and can be disabled by a flag used in Playwright.
- Replace the word "Lobby" with "Home" everywhere.

## M34: Pages

- **Home:** Greeting `"Welcome, <display name>"` when the user has no history; `"Welcome back, <display name>"` otherwise. Do not repeat the tagline in the sentence. Cards: Continue where you left off (only if an unfinished session exists), Recommended next (weakest module or mistakes due), one card per module of the active profile (practice mode only), a Mock Exams card, a Simulations card. A one-line progress strip (streak, last score, mistakes due) linking to the Dashboard. Remove the large snapshot card and the `"Open Progress Dashboard"` button. Clicking a module card opens a Dialog (Radix) to choose the set and start practice. Remove the per-card Set and Mode dropdowns and the Practice/Exam toggle from Home. Remove the pink browser-support box from the speaking card (show only inside the microphone check when live preview is unsupported). Remove the `"Past speaking reports"` button.
- **Mock Exams:** Two clearly separated options: Full mock exam, and Single module (timed, exam rules: timer, play limits). Modules and rules come from the active profile. Keep the scoring and pass-rule card (from the profile) and the list of past mock exams.
- **Simulations:** Scenario titles, descriptions, goals and role labels are written in English (for example "Landlord (formal)"). The simulated character speaks the target language. Hint phrases show the target-language phrase with its English meaning. Do not mark any of this approved. Category chips stay. Add one card with the label "Environment" and a "Coming soon" badge. No description, no links, nothing else.
- **Dashboard (reached from the avatar menu):** A toggle: Active exam (default) and All exams. Active exam view: module scores and trends, recent mock exams, mistake bank. All exams view: activity numbers only (streak, active days, total practice time, session count) plus one summary card per enrolled exam. Never combine scores of different exams. Remove the `"Formula: ..."` text from the unreviewed-mistakes card. Put a small info tooltip on the speaking-module score card: `"Estimate only; pronunciation is not assessed."` `"Retry my mistakes"`: a clearly enabled button when mistakes exist; a clear empty state when none. Do not leave a faded disabled button.
- **History:** filters for activity type and date range; an `"All exams"` option, otherwise the active exam only.
- **Profile page (avatar menu):** display name, avatar, enrolled exams (add, remove, set active), timezone.
- **Preferences page:** theme with Light, Dark and System (System is the default), timezone. No email, photo upload or occupation.
- **About:** a short description of Rumzhi (profile-neutral), `"How each module works"` generated from the active profile's modules, a short scoring and estimates note with the non-affiliation line, and developer info: `"Built by Lakshmana Kannan"` with links to `https://github.com/lakshmana24` and `https://www.linkedin.com/in/lakshmanakannank`. Remove the technology stack list. Link to Privacy and Terms.
- **Privacy, Terms, Licences pages (`/privacy`, `/terms`, `/licences`):** Privacy states exactly what M32 lists. Terms: use of the service, practice estimates are not official results, the 18+ requirement (this is the only place in the app where that wording appears besides the one-time checkbox), acceptable use, no warranty. Write plain-language drafts and mark them `"Draft for owner review"` in a code comment, not in the UI. Licences page: the open-source components list that currently sits on About, with licence names.
- **Community:** coming-soon page; neutral wording (`"other users"`), no age wording.

## M35: Time handling

- Store all timestamps as timezone-aware UTC; the API returns ISO 8601 with a `Z` suffix.
- The client converts for display using the user's saved timezone (from the profile, editable in Preferences). Fix the bug where times appear in UTC.
- Measure exam duration on the server from start to submit, excluding mock break screens; do not trust the client clock.
- Compute streaks, active days and the weekly rhythm in the user's timezone.
- Migration: treat existing naive timestamps as UTC.
- Tests with fixed timezones (`Asia/Kolkata`, `America/Los_Angeles`), including a day-boundary case such as 23:30 local time.

## M36: Content status and owner review

- Add a `status` field (`draft`, `approved`) to simulation scenarios (and any content type that lacks one). Non-owner users only see approved items; drafts are completely hidden from them, including from API responses.
- The owner sees all items with a Draft badge and an Approve action. Owner endpoints require the owner role. Approval is recorded with timestamp and username.
- Existing content that I have already approved stays approved; everything newly written by you in M34 is draft.

## M37: Tests, documentation, roadmap

- Update and extend: backend tests (auth, profiles, time, owner review), vitest, Playwright + axe in light and dark (register, onboarding, login, switch exam, nav, avatar menu, preferences theme, About, Privacy, Terms, Licences, History, Dashboard toggle).
- Write `docs/phase4.md`: what changed, final architecture of profiles and accounts, test results, open items.
- Write `docs/roadmap.md` including the future `"Environment"` feature as a note only (do not build it): an open scene with several characters, each a separate agent, no tasks or goals, in the user's chosen language, level chosen by the user and overridable, English subtitles, one coordinating call per turn to stay within free-tier model limits, more than three distinct voices needed.
- Run `scripts/check_neutral.py` and fix any new hits. Update the README status.

## Reporting format after each milestone

Changed (short list), files touched, tests run with pass counts, things you were unsure about, and what you plan next. Then wait.
