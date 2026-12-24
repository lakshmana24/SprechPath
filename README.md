# Rumzhi

Practice suite for Goethe-Zertifikat A2 German (Lesen, Hören, Schreiben, Sprechen, full mock exams, and ungraded real-life speaking simulations). **For exams and everyday.**

> **Disclaimer:** Practice estimate only, not an official result. Not affiliated with Goethe-Institut or telc. Intended for adults (18+) only.

## Current status (Phase 1 M0–M8 Complete; Phase 2 M9–M16 Complete; Phase 3 M20–M27 Complete)

- **M0 (Skeleton):** FastAPI backend (`GET /api/health`, `pydantic-settings` config) and React + Vite + TypeScript + Tailwind frontend wired through Vite's `/api` and `/ws` proxy.
- **M1 (Auth & session cap):** Invite-code login, signed `HttpOnly` `SameSite=Lax` cookie, `/api/me`, per-IP login rate limit, and `MAX_CONCURRENT_SESSIONS` semaphore on `/ws/exam`.
- **M2 (Provider layer):** `httpx`-based Groq Whisper STT, round-robin/headroom Groq LLM router with `429` `Retry-After` cooldown + timeout fallback, browser TTS + Piper/local-STT stubs, optional Llama Prompt Guard 2 check, and `app.tools.check_providers`.
- **M3 (Content bank & exam state machine):** Original Goethe-A2 card bank (`backend/content/profiles/de-goethe-a2/sprechen/a2_cards.json`), profile prompt packs (`prompts.json`), and async deterministic state machine with talk-share tracking and brevity post-checks (`exam.py`).
- **M4 (Text-only exam over WebSocket):** Full `/ws/exam` turn pipeline with frame size validation, typed WebSocket client (`lib/ws.ts`), and `Consent → Lobby → ExamRoom` UI (`Cards`, `Transcript`, typed German input, `I need a repeat`, `Skip card`, `End exam`).
- **M5 (Voice in):** Silero VAD (`@ricky0123/vad-web`) + 16 kHz mono WAV encoder (`audio.ts` + Vitest tests), Web Speech live preview (`speech.ts`, `de-DE`), binary WAV transcription via Groq Whisper on `/ws/exam`, automatic mic-mute while thinking/bot speaking, and `<StrictMode>` WebSocket cleanup fix (`ws.ts`).
- **M6 (Voice out & full loop):** Browser `speechSynthesis` (`BotSpeaker`) with distinct Examiner/Partner `de-DE` voices and audio-out mute toggle, Whisper `STT_PROMPT` + `STT_TEMPERATURE` + tuned VAD thresholds, and structured server + client turn latency logging.
- **M7 (Report & history):** SQLAlchemy 2 + Alembic SQLite persistence (`sessions`, `turns`, `reports` with zero audio columns), strict Pydantic report generation with 1 retry (`report.py`), user-scoped `/api/sessions` & `/api/sessions/{id}/report`, and refresh-safe `Report` + `History` screens.
- **M8 (Hardening):** Production `INFO` log redaction (`APP_ENV=prod` / `LOG_TRANSCRIPTS_AT_INFO=false`), TTS stub/outage protection, WS drop reconnect + STT-outage text fallback + mic retry in `ExamRoom`, size checks, and this 10-minute verification script.
- **M9 (Content pipeline & review tools):** Pydantic schemas (`Lesen`, `Hören`, `Schreiben`) in `content_bank.py`, offline Groq content generator + independent blind solver pass + A2 readability/grammar checks (`app.tools.content`), approval gate, and key-free `GET /api/modules`.
- **M10 (Lesen module):** Three generated Lesen sets (`set1`, `set2`, `set3`) exported for review in `exports/lesen_set*_review.md`, Alembic migration `0002` (`attempts` + `mistakes`), deterministic Lesen scoring (`20` raw × `SCORE_SCALE_FACTOR` = `25.0`, Teil 4 `X` / duplicate-ad edge cases), `/api/attempts` lifecycle with autosave/resume and mistake logging, and split-pane `LesenPlayer` (30-min exam countdown, Teile 1–3, Teil 4 tap/drag/keyboard matching + `X`, Practice vs. Exam results).
- **M11 (Piper infrastructure and voices):** Isolated `PIPER_PYTHON` worker (`piper_worker.py`), async `PiperTTSProvider` with SHA-256 WAV cache + `AUDIO_CACHE_MAX_MB` cleanup, cookie-authenticated `/api/audio/{filename}` route with strict hex validation, voice pool (`voices.json` + `voices.py`), `app.tools.voices audition` CLI, migration `0003` (`voice_seed` + `voice_assignment_json` on `sessions`), distinct random Examiner/Partner voices + gender-aligned prompts, and `BotSpeaker` audio playback with seamless browser `speechSynthesis` fallback.
- **M12 (Hören module):** Three generated Hören sets (`set1`, `set2`, `set3`) exported for review in `exports/hoeren_set*_review.md`, Alembic migration `0004` (`play_counts_json` on `attempts`), pure-Python PCM WAV stitching + resampling (`hoeren_audio.py`, no `ffmpeg`), `app.tools.content render-audio` CLI, server-enforced `GET /api/attempts/{id}/audio/{item_id}` play limits, deterministic Hören scoring (`score_hoeren`), and `HoerenPlayer` with plays-left badges and `HOEREN_PAUSE_BEFORE_REPEAT_MS` repeat countdowns.
- **M13 (Schreiben module):** Three generated Schreiben sets (`set1`, `set2`, `set3`) exported to `exports/schreiben_set*_review.md`, Alembic migration `0005` (`evaluations_json` on `attempts`), deterministic pre-checks (word range / `<50%` Grade-E zeroing, greeting/closing, `du` vs `Sie`), prompt-injection-guarded strict-JSON LLM evaluation (`schreiben.py`), `POST /api/schreiben/{id}/evaluate` & `/submit` (`10 + 10 = 20` raw × `1.25` = `25`), and `SchreibenPlayer` (3-point checklist, live word counter, disabled spellcheck/autocorrect in Exam mode, bilingual DE/EN corrections).
- **M14 (UI & animation pass):** CSS-first light/dark themes (`prefers-color-scheme`), `@media (prefers-reduced-motion: reduce)` fallbacks, 44px minimum touch targets, home hub (`Full Mock` preview, `Progress` + `Mistake Bank` live counts via `GET /api/overview`, 4-skill cards), `Cards` 3D flip hints, `ExamRoom` animated `BotAvatar` + live Web Audio `AnalyserNode` `MicWaveform`, `HoerenPlayer` custom play button with SVG progress ring + plays-left dots + waveform bars, urgent pulsing timers, progress bars, and `AnimatedCounter` score count-up.
- **M20–M27 (Phase 3):** Rebrand to **Rumzhi**, data-driven exam profiles & cascading entry selector (`de-goethe-a2` active; other catalog entries disabled with `Coming soon`), batch content tooling with topic registry/balance checks & unseen-first/LRU rotation (`content_quality.py`, migration `0008`), **Warm Studio** design system (`tokens.css`, light/dark toggle, zero-dep accessible UI wrappers in `RadixPrimitives.tsx`), responsive `AppShell` with History-API routing & legacy `#...` redirects, unified `/history` (`GET /api/history`), lazy-loaded routes & Silero VAD/ONNX bundle split, and ungraded real-life **Simulations** (12 original A2 scenarios, `SimulationSession`, migration `0009`). See [docs/phase3.md](docs/phase3.md) for full details.

## Known Deviations from Official Goethe-Zertifikat A2

- **Hören Teil 2 and Teil 3 answer options:** The official exam uses pictures for Teil 2 (matching a–i) and Teil 3 (multiple choice a–c). Because Rumzhi does not generate raster pictures for listening options, **icon/emoji + short German text labels** are used instead (`HoerenIconOption`).

## Prerequisites

- **Python 3.12+** (`VERIFY:` developed and tested on Python 3.14.7; verify clean install on Python 3.12 on your personal laptop)
- **Node.js 20+** and **npm** (tested on Node v24.20.0 / npm 11.19.0)
- **Free Groq API key** (`GROQ_API_KEY` in `.env`)
- No Docker, Tailscale, Cloudflare, ffmpeg, or GPU required.

## Setup (Work Laptop — Windows PowerShell)

1. **Create `.env` from `.env.example`** and set `GROQ_API_KEY`:
   ```powershell
   Copy-Item .env.example .env
   ```

> **Upgrading from an earlier local setup:** Renaming the session cookie (`rumzhi_session`) and signing salt invalidates existing cookies, so previously signed-in users will be logged out once. The default database filename also changed from `backend/sprechpath.db` to `backend/rumzhi.db`. If `rumzhi.db` does not exist yet while `sprechpath.db` is present, the backend falls back to `sprechpath.db` automatically with a warning; you can rename it at any time:
> ```powershell
> Rename-Item backend/sprechpath.db rumzhi.db   # or on macOS/Linux: mv backend/sprechpath.db backend/rumzhi.db
> ```

2. **Backend setup:**
   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
   .\.venv\Scripts\alembic.exe upgrade head
   ```

3. **Frontend setup** (use `npm.cmd` if PowerShell blocks `npm.ps1`):
   ```powershell
   cd frontend
   npm.cmd install
   ```

## Setup (Personal Laptop — Linux / macOS / Windows)

`VERIFY:` Steps below are standard for Linux/macOS and should be verified on the personal laptop.

1. **Clone and create `.env`:**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` before exposing to LAN/remote users:
   - Set `APP_ENV=prod` (automatically suppresses user transcript text from `INFO` logs).
   - Set a strong random `SECRET_KEY`.
   - Replace `INVITE_CODES` with your own codes.
   - Set `GROQ_API_KEY`.
   - Set `LOG_TRANSCRIPTS_AT_INFO=false`.
   - Set `COOKIE_SECURE=true` only if serving over HTTPS; keep `false` for plain HTTP on `localhost`/LAN.
   - Set `CORS_ORIGINS` to your frontend origin(s).

2. **Backend setup:**
   ```bash
   cd backend
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements-dev.txt
   alembic upgrade head
   ```

3. **Frontend setup:**
   ```bash
   cd frontend
   npm install
   ```

## Running locally

Start the backend (from `backend/`):
```powershell
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
```

Start the frontend (from `frontend/`):
```powershell
npm.cmd run dev
```

Open `http://localhost:5173` in Chrome or Edge.

## Tests and checks

Backend tests (from `backend/`):
```powershell
.\.venv\Scripts\pytest.exe -v
```

Frontend tests, type-check, lint, and production build (from `frontend/`):
```powershell
npm.cmd run test
npm.cmd run typecheck
npm.cmd run lint
npm.cmd run build
```

Groq provider smoke check (requires `GROQ_API_KEY` in `.env`, run from `backend/`):
```powershell
.\.venv\Scripts\python.exe -m app.tools.check_providers
```

Offline content generation & review CLI (from `backend/`):
```powershell
.\.venv\Scripts\python.exe -m app.tools.content generate lesen set1 --teil 1
.\.venv\Scripts\python.exe -m app.tools.content generate-batch lesen --count 3
.\.venv\Scripts\python.exe -m app.tools.content generate-cards --teil 1 --count 6
.\.venv\Scripts\python.exe -m app.tools.content export-review lesen set1
.\.venv\Scripts\python.exe -m app.tools.content review-queue
.\.venv\Scripts\python.exe -m app.tools.content status
.\.venv\Scripts\python.exe -m app.tools.content render-audio --pending
# User-only approval commands (never run by agents):
.\.venv\Scripts\python.exe -m app.tools.content approve <item_id>
.\.venv\Scripts\python.exe -m app.tools.content approve-set lesen set4
.\.venv\Scripts\python.exe -m app.tools.content reject <item_id> --reason "Ambiguous"
```

Piper German voices setup & audition (separate Python 3.12 venv, never in `backend/.venv`):
```powershell
uv venv --python 3.12 .venv-piper
uv pip install --python .\.venv-piper\Scripts\python.exe piper-tts
# In .env:
#   PIPER_PYTHON=./.venv-piper/Scripts/python.exe
#   TTS_PROVIDER=piper
cd backend
.\.venv\Scripts\python.exe -m app.tools.voices list
.\.venv\Scripts\python.exe -m app.tools.voices audition
```
Listen to the WAV samples in `audio_cache/audition/` and update `gender` (`"female"` or `"male"`) in `backend/content/voices/de.json`.

## 10-Minute Manual Test Script (Personal Laptop)

Run this checklist after pulling and configuring `.env` on your personal laptop:

1. **Automated baseline (2 min):**
   - Run `pytest -v` in `backend/` (all unit & WS integration tests pass without network).
   - Run `npm run test`, `npm run typecheck`, `npm run lint`, and `npm run build` in `frontend/`.
   - Run `python -m app.tools.check_providers` in `backend/` and confirm all `LLM_MODELS` and `whisper-large-v3-turbo` return `[OK]`.
2. **Start servers & verify health (1 min):**
   - Start `uvicorn app.main:app --host 127.0.0.1 --port 8000` and `npm run dev` (or `npm run preview` for built assets).
   - Open `http://localhost:5173` in Chrome or Edge and confirm the header pill shows `backend OK`.
3. **Auth, consent & seat cap check (2 min):**
   - Try a wrong invite code -> confirm login is rejected (`Invalid invite code.`).
   - Sign in with a valid invite code from `.env` and your display name.
   - Check the 18+ and privacy checkboxes on Consent -> confirm navigation to Lobby.
4. **Full voice exam loop (3 min):**
   - Click **Start mock exam** and allow microphone permission.
   - Listen to the Examiner intro (confirm mic badge shows `Bot speaking (mic muted)` while audio plays).
   - Speak German in `Intro`, `Teil 1`, `Teil 2`, and `Teil 3` (or use **Skip card** / **Type instead** to move quickly). Confirm grey interim preview appears while speaking and is replaced by the Groq transcript.
   - Test **I need a repeat** and **Audio out: On / Muted**.
   - Check the backend terminal logs for `Turn latency` and `Client turn latency` lines (and confirm no user transcript text appears in `INFO` logs when `APP_ENV=prod` or `LOG_TRANSCRIPTS_AT_INFO=false`).
5. **Report, refresh & error recovery (2 min):**
   - Complete the exam and click **View feedback report**. Confirm the practice-estimate disclaimer, Task fulfilment, Language, Pronunciation (`Not assessed in this version`), mistakes, 5 phrases, and per-part talk share render.
   - Press **F5 / Refresh** on `/report/<id>` -> confirm the report reloads from SQLite. Open **History** (`/history`) -> reopen the report from the unified timeline.
   - Optional resilience check: stop `uvicorn` mid-exam -> confirm `ExamRoom` shows the disconnect banner with **Reconnect & start new exam**; start `uvicorn` again and click reconnect.

## How to run the full test suite

All automated suites run locally without any API keys or external network requests:

1. **Backend unit, migration, content lint & leak tests (`pytest`):**
   ```powershell
   cd backend
   .\.venv\Scripts\alembic.exe upgrade head
   .\.venv\Scripts\pytest.exe -v
   ```
2. **Frontend unit tests, type-check, lint & production build:**
   ```powershell
   cd frontend
   npm.cmd run test
   npm.cmd run typecheck
   npm.cmd run lint
   npm.cmd run build
   ```
3. **Playwright E2E + `@axe-core/playwright` accessibility suite (`FAKE_PROVIDERS=true`):**
   ```powershell
   # First time only (downloads Chromium):
   cd frontend
   npx.cmd playwright install chromium

   # Run full browser E2E suite (starts isolated backend + Vite on ports 8001 / 5174):
   npm.cmd run e2e
   ```

## Visual & Reduced-Motion Check List (M14)

Run these quick browser checks in Chrome or Edge at desktop (`1280×800`) and mobile (`375×812`) viewports:

1. **Home hub & mobile layout:** Confirm 4 skill cards (`Lesen`, `Hören`, `Schreiben`, `Sprechen`), the `Full Mock Exam` card, `Your Progress`, and `Mistake Bank` render without horizontal scrollbars (`scrollWidth <= innerWidth`) and every button/select/tab is easy to tap (`>= 44 px` height).
2. **Dark / light system theme:** Toggle OS or DevTools `Emulate CSS prefers-color-scheme: dark` -> confirm surfaces switch smoothly to dark slate with crisp text contrast across Login, Lobby, ExamRoom, players, and Report.
3. **Interactive animations:**
   - **Sprechen:** Watch `BotAvatar` transition (`Thinking...` -> `Speaking` -> `Listening`), watch live `MicWaveform` bars move when speaking into the microphone, and click/Enter a Teil 1 or Teil 2 card to test the 3D card flip hint.
   - **Hören:** Click the custom circular Play button -> verify the SVG progress ring fills during playback, waveform bars animate, and the `"plays left"` dots step down accurately.
   - **Results & Progress:** Answer questions to watch the progress bar fill, and submit a Practice module to watch `AnimatedCounter` count up the score.
4. **Reduced motion (`prefers-reduced-motion`):** Open Chrome DevTools → `Rendering` → set `Emulate CSS media feature prefers-reduced-motion: reduce`. Confirm pulses, waveform animations, flip transitions, and score count-up animations are disabled while all functionality, focus outlines, and final numbers remain clear.

## Full Mock Exam, Scoring & Progress (M15)

- **Full Mock Flow:** `Lesen (30m) → Break → Hören (30m) → Break → Schreiben (30m) → Break → Sprechen (~15m) → Final Practice Results`.
  - No mid-exam hints, scores, or item rationales are revealed during the mock; all results unlock after Sprechen finishes.
  - Break screens persist between modules and support browser refresh/resume via `/mock/<mock_id>` (legacy `#mock=<mock_id>` redirects automatically). Next-module 30-minute timers start only when leaving each break screen.
- **100-Point Practice Estimate & Pass Criteria:**
  - `Lesen`, `Hören`, and `Schreiben` each scale from `20` raw points (`× SCORE_SCALE_FACTOR`, default `1.25`) to `25` points (`75` written max).
  - `Sprechen` maps the qualitative rubric scores (`task_fulfilment` `0–5` + `language` `0–5`; `pronunciation` is **not assessed**) to `0–25` via `SPRECHEN_SCORE_FORMULA`:
    - `default`: `((task_fulfilment + language) / 10) * 25` (e.g. `3 + 3` maps to `15 / 25`).
    - `conservative`: `((task_fulfilment + language) / 10) * 20` (caps maximum at `20 / 25` while pronunciation is unassessed).
  - Estimated pass check (`PASS_TOTAL=60`, `PASS_WRITTEN_MIN=45` of `75`, `PASS_ORAL_MIN=15` of `25`). All results are explicitly labelled practice estimates, never official Goethe-Institut results.
- **Progress Dashboard & Unified History (`/dashboard`, `/history`):**
  - Displays gentle practice rhythm (active days last 7 / streak), per-skill `/25` score trends, completed simulation counts, recent mock breakdowns, and an interactive **Retry my mistakes** quiz (`GET /api/mistakes/retry`, `POST /api/mistakes/retry`) that clears mastered items (`reviewed_at`).
  - `/history` merges Lesen, Hören, Schreiben, Sprechen, Full Mock, and Simulation sessions in one timeline filterable by type and date range.

## Exam Profiles & Speaking Simulations (Phase 3)

- **Exam Profiles:** `backend/content/catalog.json` defines available and placeholder (`Coming soon`) languages/exams/levels; active exam rules, timers, scoring thresholds, locales, and prompt packs live under `backend/content/profiles/<profile_id>/`.
- **Simulations (`/simulations`):** 12 ungraded real-life A2 speaking scenarios across `Housing`, `University`, `Daily life`, `Health`, `Travel`, and `Work` with live goal tracking, local zero-AI `"Help me"` hint phrases, shared seat cap with `/ws/exam`, and plain-language coach reports (no numeric score, no pass/fail, pronunciation `"Not assessed in this version"`). Scenarios remain unapproved until reviewed.

## Verification notes (`VERIFY:`)

- `VERIFY:` Python 3.12 exact environment compatibility (M0–M8 verified on Python 3.14.7).
- `VERIFY:` Personal laptop (non-Windows) setup, `COOKIE_SECURE=true` behind HTTPS, and the 10-minute manual test script.
- `VERIFY:` Live Llama Prompt Guard 2 response format (`SAFETY_CHECK_ENABLED=true`) against Groq (tested with mocked HTTP responses in `test_providers.py`).
- `VERIFY:` Live Groq LLM JSON report output across all 3 default models in a completed browser exam (mocked JSON + retry tested in `test_report_and_db.py` and `test_ws_exam.py`).
- `VERIFY:` Live Groq `CONTENT_MODEL` + `SOLVER_MODEL` generation via `python -m app.tools.content generate` (pipeline, blind solver isolation, and mismatch detection verified with mocked LLM tests in `test_content_pipeline.py`; live Lesen sets `set1`–`set3` generated and exported to `exports/lesen_set*_review.md` awaiting your human approval, including 1 `needs_fix` Teil 4 item per set).
- `VERIFY:` Manual end-to-end Lesen check in the browser for both **Practice** mode (per-item rationales) and **Exam** mode (30-minute timer, score only, refresh/resume via `#lesen=<attempt_id>`, Teil 4 tap/drag/keyboard matching + `X`) after approving items (or setting `ALLOW_UNAPPROVED_CONTENT=true` in `.env` during dev).
- `VERIFY:` Listen to `audio_cache/audition/*.wav` from `python -m app.tools.voices audition` and fill in verified `gender` (`"female"` / `"male"`) in `backend/content/voices.json`, then run a full Sprechen exam in the browser with `TTS_PROVIDER=piper` to verify end-to-end audio playback and mic-mute timing.
- `VERIFY:` Review and approve `exports/hoeren_set1_review.md`–`set3_review.md` (including `hoeren_set1_t2_3` and `hoeren_set3` flagged items), optionally pre-warm audio with `python -m app.tools.content render-audio set1`, and complete a live browser Hören Exam-mode run confirming 2nd-play refusal on `Teil 2`/`Teil 3` and the 4s pause before repeat on `Teil 1`/`Teil 4`.
- `VERIFY:` Confirm the exact 4-criterion wording/layout inside Goethe's official `Goethe-Zertifikat A2 Modellsatz` PDF examiner sheet (`goethe.de` sources confirm `10` raw points Teil 1 + `10` raw points Teil 2 = `20` raw × `1.25` = `25`, split between *Aufgabenerfüllung* and *Sprache*, plus Grade-E `0`-point `<50%` length rule; Rumzhi subdivides into *Aufgabenerfüllung*, *Kohärenz*, *Wortschatz*, and *Strukturen* at `2.5` pts each).
- `VERIFY:` Review and approve `exports/schreiben_set1_review.md`–`set3_review.md`, then submit one strong and one weak Schreiben text in the live browser against Groq LLM to inspect live bilingual DE/EN corrections and scores.
- `VERIFY:` Manual walkthrough of the M14 Visual & Reduced-Motion Check List above across mobile (`375px`), dark theme, `BotAvatar` + live `MicWaveform`, Hören progress ring, and `prefers-reduced-motion: reduce`.
- `VERIFY:` Complete a live 4-module Mock Exam in Chrome/Edge (`Start Full Mock Exam` -> Lesen -> F5 refresh mid-module -> Break -> Hören -> Break -> Schreiben -> Break -> Sprechen -> Final 100-pt Results) and retry unreviewed mistakes on `#dashboard`.
