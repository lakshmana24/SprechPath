# Rumzhi

**For exams and everyday.**

Rumzhi is a practice platform for language exams and everyday language use. It is not tied to one language, one exam, or one level. Users can enrol in multiple exam profiles while keeping one profile active at a time. The active exam profile determines the modules and their display names, mock exam structure, everyday simulations, content sets, scoring rules, and non-affiliation wording.

> **Disclaimer:** Scores and feedback are practice estimates only, not official exam results. Rumzhi is not affiliated with, endorsed by, or connected to any official exam provider.

## Features

- **Exam Modules:** Individual module practice and timed exam modes defined by the active profile (reading, listening, writing, and speaking module types), with autosave and refresh-and-resume support.
- **Full Mock Exams:** Runs the active profile's full module sequence with persistent break screens, server-tracked timing, hidden mid-exam feedback, and a combined practice estimate at the end.
- **Simulations:** Ungraded real-life speaking conversations with an AI character in the target language, clear communicative goals, optional local hint phrases, live transcript, typed fallback, and plain-language feedback.
- **Progress Dashboard & Mistake Bank:** Tracks per-module score trends, gentle practice streaks, completed simulation counts, and an interactive retry deck for unreviewed mistakes.
- **Unified History:** Single newest-first timeline of module attempts, speaking sessions, mock exams, and simulations with type and date filters.
- **Local-First Audio & Design System:** In-browser voice activity detection (Silero VAD), Web Speech live preview with typed fallback, optional local Piper TTS, responsive light/dark **Warm Studio** design system powered by Radix UI primitives, and self-hosted wordmark fonts.

## Exam Profile Concept

Every exam lives under `backend/content/profiles/<profile_id>/` and is registered in `backend/content/catalog.json`:

- `profile.json`: language code and name, exam name, level, module definitions (IDs, names, timers, item counts, scoring scales), pass rules, locale settings, readability limits, and paths.
- `prompts.json`: target-language and exam-specific prompts for speaking roles, evaluation, reports, and offline content generation.
- Content subdirectories for exam modules, speaking card banks, and simulation scenarios, each gated by human approval (`ALLOW_UNAPPROVED_CONTENT=false` in production).

The first available profile included in the repository is **`de-goethe-a2`** (German, Goethe-Zertifikat A2). Additional catalog entries appear as **Coming soon** placeholders.

## Tech Stack

- **Frontend:** React 19, Vite, TypeScript, Tailwind CSS v4, Radix UI primitives (`dialog`, `select`, `tabs`, `tooltip`), `@fontsource/unbounded`, `@fontsource/noto-sans-tamil`, `@ricky0123/vad-web` (ONNX Runtime Web).
- **Backend:** Python 3.12+, FastAPI, SQLAlchemy 2, Alembic, SQLite (default local database), `httpx` async provider clients (Groq LLM / Whisper STT), optional isolated Piper TTS subprocess.
- **Testing & Quality:** `pytest`, `vitest`, `eslint`, `tsc`, Playwright + `@axe-core/playwright` (light and dark modes), and `scripts/check_neutral.py`.

## Local Setup

### Prerequisites

- **Python 3.12+**
- **Node.js 20+** and **npm**
- **Groq API key** (`GROQ_API_KEY` in `.env` for live AI/STT features; automated tests run offline with `FAKE_PROVIDERS=true`).

### 1. Environment file

```powershell
Copy-Item .env.example .env
```

Fill in `GROQ_API_KEY`, `SECRET_KEY`, and `INVITE_CODES` in `.env`. Keep `APP_ENV=dev` and `COOKIE_SECURE=false` for local HTTP development.

### 2. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
```

### 3. Frontend

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

Open `http://localhost:5173` in Chrome or Edge.

### Optional: Local Piper TTS

Create a separate Python 3.12 environment for Piper (never inside `backend/.venv`) and place `.onnx` + `.onnx.json` models in `voices/`:

```powershell
uv venv --python 3.12 .venv-piper
uv pip install --python .\.venv-piper\Scripts\python.exe piper-tts
```

Then set in `.env`:

```env
TTS_PROVIDER=piper
PIPER_PYTHON=./.venv-piper/Scripts/python.exe
```

Verify providers and voices from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m app.tools.check_providers
.\.venv\Scripts\python.exe -m app.tools.voices list
```

## Content Tooling

Offline content commands (run from `backend/`):

```powershell
.\.venv\Scripts\python.exe -m app.tools.content status
.\.venv\Scripts\python.exe -m app.tools.content review-queue
.\.venv\Scripts\python.exe -m app.tools.content generate-batch --module all --max-sets 3
.\.venv\Scripts\python.exe -m app.tools.content generate-cards --teil 1 --count 6
.\.venv\Scripts\python.exe -m app.tools.content export-review <module> <set_id>
.\.venv\Scripts\python.exe -m app.tools.content render-audio --pending
```

Content approval (`approve` / `approve-set`) is strictly owner-only.

## Running Tests

All suites run locally without API keys or external network requests:

```powershell
# Backend unit, migration, simulation, security, and neutrality guard tests
cd backend
.\.venv\Scripts\pytest.exe -v

# Neutrality guard directly (from repo root)
backend\.venv\Scripts\python.exe scripts\check_neutral.py

# Frontend typecheck, lint, unit tests, and production build
cd frontend
npm.cmd run typecheck
npm.cmd run lint
npm.cmd run test
npm.cmd run build

# Playwright E2E + Axe accessibility checks (light and dark modes)
npx.cmd playwright install chromium   # first time only
npm.cmd run e2e
```

## Project Status

- **Phases 1–3 (`M0`–`M27`):** Complete (core platform, first exam profile `de-goethe-a2`, batch content tooling, Warm Studio design system with Radix UI & self-hosted wordmark fonts, History-API navigation, unified history, bundle splitting, and ungraded simulations).
- **Phase 4 (`M30`–`M37`):** Complete — neutrality audit & guard, single-source exam profiles with `ProfileScorer`, username/password accounts (`argon2-cffi`) with onboarding & owner CLI, Radix DropdownMenu app shell & footer links, revised pages (Home, Mock Exams, Simulations, Dashboard, History, About, Profile, Preferences, Privacy, Terms, Licences), UTC/timezone handling with server-side duration, and owner-only simulation approval gating. See [docs/phase4.md](docs/phase4.md) and [docs/roadmap.md](docs/roadmap.md).
- Historical milestone notes remain in [docs/phase2.md](docs/phase2.md) and [docs/phase3.md](docs/phase3.md).
- Full neutrality audit results live in [docs/neutrality_audit.md](docs/neutrality_audit.md).
