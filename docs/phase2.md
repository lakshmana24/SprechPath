> **Historical record:** This document describes the first exam profile (`de-goethe-a2`) and product state at the end of Phase 2; see `README.md` for the current profile-agnostic platform overview.

# SprechPath — Current Project State (Phase 2 & Phase 3 Baseline)

**Date:** 2026-12-23  
**Git Commit:** `d4026cfef634953efc353cc67a8d23eea81c28e4` (`d4026cf` on `master`)  
**Scope Documented:** All code, config, content, migrations, tests, and documentation currently in the repository (`M0`–`M19`), evaluated against `docs/MASTER_PROMPT_PHASE2.md` (`M9`–`M16`) and subsequent Phase 3 commits (`M17`–`M19`).

---

## 1. Summary

**SprechPath** (`Goethe-Zertifikat A2 Practice Suite`) is a local-first, invite-gated React + FastAPI web application for practising all four modules of the **Goethe-Zertifikat A2** German exam (**CEFR level A2**) — **Lesen** (Reading), **Hören** (Listening), **Schreiben** (Writing), and **Sprechen** (Speaking) — either individually (Practice or 30-minute Exam mode) or sequentially as a combined 100-point **Full A2 Mock Exam** with breaks, score reports, progress tracking, and an interactive Mistake Bank. All Phase 2 milestones (`M9`–`M16`) are complete in the codebase alongside three follow-up Phase 3 refinements (`M17`–`M19`: full `20/20` approved content sets, voice gender calibration, full-suite branding/theme polish, and a Full-Mock-only animated Examiner/Partner stage). Every score is explicitly labelled as a practice estimate, never an official exam result.

---

## 2. Milestone Status (vs. `docs/MASTER_PROMPT_PHASE2.md`)

### Phase 2 Milestones (`M9`–`M16`)

| Milestone | Planned Scope (`MASTER_PROMPT_PHASE2.md`) | Status | Evidence (Repo Files & Tests) |
| --- | --- | --- | --- |
| **M9: Content pipeline & review tools** | Schemas (`Lesen`, `Hören`, `Schreiben`), generator CLI + blind solver pass + A2 limit checks, review CLI (`export-review`, `approve`, `reject`, `status`), approved-only loader, key-leak/mismatch tests. | **done** | `backend/app/content_bank.py`, `backend/app/tools/content.py`, `backend/tests/test_content_pipeline.py` (5 tests) |
| **M10: Lesen module** | 3 generated sets, `20` raw × `1.25` = `25` scoring, 30m timer, split passage view, Teil 4 click/drag/keyboard + `X`, autosave, practice/exam feedback split, mistake recording, scoring edge tests. | **done** | `backend/content/lesen/set1..3.json`, `backend/alembic/versions/0002_attempts_and_mistakes.py`, `backend/app/attempts.py`, `frontend/src/components/LesenPlayer.tsx`, `backend/tests/test_lesen.py` (3 tests) |
| **M11: Piper infrastructure & voices** | Isolated `PIPER_PYTHON` JSONL worker (`piper_worker.py`), async `PiperTTSProvider`, SHA-256 WAV cache + size limit, `/api/audio/{filename}`, `voices.json`, `voices audition` CLI, seeded distinct Examiner/Partner voices + gender persona match, browser fallback, unit tests. | **done** | `backend/app/piper_worker.py`, `backend/app/providers/tts_piper.py`, `backend/app/audio_cache.py`, `backend/app/voices.py`, `backend/content/voices.json`, `backend/app/tools/voices.py`, `backend/alembic/versions/0003_session_voices.py`, `backend/tests/test_voices_and_piper.py` (4 tests) |
| **M12: Hören module** | `render-audio` CLI, first-use PCM stitching + resampling (`no ffmpeg`), server play-count limits (`2` for T1/T4, `1` for T2/T3), repeat pause, icon+label T2/T3 options, 3 sets, scoring + mistake capture, tests. | **done** | `backend/app/hoeren_audio.py`, `backend/alembic/versions/0004_attempt_play_counts.py`, `backend/content/hoeren/set1..3.json`, `frontend/src/components/HoerenPlayer.tsx`, `backend/tests/test_hoeren.py` (5 tests) |
| **M13: Schreiben module** | 3 sets (`du` SMS `20–30w`, `Sie` email `30–40w`), checklist, live word counter, spellcheck off in exam mode, deterministic checks + injection-guarded strict JSON LLM rubric, equal `20`-pt split fallback, tests. | **done** | `backend/app/schreiben.py`, `backend/alembic/versions/0005_attempt_evaluations.py`, `backend/content/schreiben/set1..3.json`, `frontend/src/components/SchreibenPlayer.tsx`, `backend/tests/test_schreiben.py` (4 tests) |
| **M14: UI & animation pass** | 4-skill hub, card flip, progress bar, urgent timer pulse, score count-up, live `AnalyserNode` mic waveform, animated `BotAvatar`, Hören SVG ring + dots, CSS-first light/dark theme, `44px` touch targets, `prefers-reduced-motion`. | **done** | `frontend/src/index.css`, `frontend/src/lib/motion.ts`, `frontend/src/components/ui/MotionPrimitives.tsx`, `frontend/src/components/Cards.tsx`, `frontend/src/components/Lobby.tsx`, `frontend/src/components/ui/MotionPrimitives.test.ts` (2 tests) |
| **M15: Full mock exam, progress & mistake bank** | `Lesen -> Break -> Hören -> Break -> Schreiben -> Break -> Sprechen -> 100-pt Result`, zero mid-mock feedback, configurable Sprechen `/25` formula + disclaimer, refresh/resume, dashboard timelines, streak, mistake retry. | **done** | `backend/alembic/versions/0006_mock_exams.py`, `backend/app/mock_exam.py`, `backend/app/progress.py`, `frontend/src/components/MockExamRunner.tsx`, `frontend/src/components/Dashboard.tsx`, `backend/tests/test_mock_and_progress.py` (4 tests) |
| **M16: Testing & hardening (Playwright)** | `FAKE_PROVIDERS=true` mode (blocked in `prod`), `frontend/e2e/` + fake-media flags + small WAV fixture, Login/Lesen/Hören/Schreiben/Sprechen/Mock+refresh/reduced-motion/mobile/seat-cap E2E + Axe audit, content-lint & leak tests, `npm run e2e`, docs. | **done** | `backend/app/providers/fakes.py`, `frontend/playwright.config.ts`, `frontend/e2e/exam.spec.ts`, `frontend/e2e/fixtures/german_sample.wav`, `backend/tests/test_content_lint_and_hardening.py` (5 tests), `README.md`, `docs/draft1.md` |

### Additional Commits Present After M16 (`M17`–`M19`)

- **M17 (`4a1fb8c`):** Fixed all `10` flagged `needs_fix` items across the 9 content sets, replaced placeholder icon text (`icon_*`, `*.png`) with Unicode emojis, marked all `126` items `"approved"` (`20/20`, `20/20`, `2/2` per set), and calibrated `backend/content/voices.json` genders (`Kerstin` = `female`, `Ramona` = `female`, `Thorsten` = `male`).
- **M18 (`6db4e39`):** Rebranded UI header and navigation from Sprechen-focused copy to `Goethe-Zertifikat A2 Practice Suite`, added per-skill theme colors, extended 3D card flips to Sprechen Teil 3 (`Cards.tsx`), and added 3D mistake flashcards to `Dashboard.tsx`.
- **M19 (`d4026cf`):** Added `frontend/src/components/ui/AnimatedExamStage.tsx` displaying male/female Examiner & Partner SVG characters matched to `voiceInfo` genders and synced to active playback exclusively when `ExamRoom` runs inside `MockExamRunner` (`mockId` set).

### Deviations & Omissions vs. `MASTER_PROMPT_PHASE2.md`

- **Hören Teile 2 & 3 visuals:** Uses Unicode emoji + short German label (`HoerenIconOption`) instead of raster pictures (explicitly noted in `README.md`).
- **Schreiben criteria & split:** Official model exam PDF examiner sheets were not confirmed on disk; implemented equal `10.0 + 10.0 = 20.0` raw split across `task_fulfilment`, `coherence`, `vocabulary`, and `structures` (`0.0–2.5` each, aligned to grades `A`–`E` with `<50%` words zeroing `task_fulfilment`), flagged with `VERIFY:` in `README.md`.
- **Gitignore cleanup gap:** `.gitignore` excludes `voices/`, `audio_cache/`, `*.wav` (except `frontend/e2e/fixtures/german_sample.wav`), `exports/`, `frontend/playwright-report/`, `frontend/test-results/`, and `frontend/e2e/.tmp/`. Untracked local `.venv-piper/`, `voices/`, `audio_cache/`, `exports/`, `frontend/e2e/.tmp/` exist in the working directory.
- **README header staleness:** `README.md` line 7 still reads `(Phase 1 M0–M8 Complete; Phase 2 M9–M11 Complete)` even though sections below document through M16.

---

## 3. Feature Inventory

### Sprechen (`backend/app/exam.py`, `report.py`, `frontend/src/components/ExamRoom.tsx`, `Cards.tsx`, `Report.tsx`)
- **Flow & parts:** Deterministic async state machine: `LOBBY → INTRO → TEIL1 → TEIL2 → TEIL3 → FINISHED → REPORT`.
  - **INTRO:** Examiner greets learner using gender-matched intro (`Prüferin Frau Weber` / `Prüfer Herr Weber`), learner introduces themselves; transitions to Teil 1 after 1 user turn.
  - **TEIL1 (4 cards/side, configurable via `TEIL1_CARDS_PER_SIDE`):** Alternating subphases (`user_ask` -> bot answers + asks -> user answers -> bot acknowledges + invites next card) across 4 cards from 12 original keyword sets in `a2_cards.json`.
  - **TEIL2:** Solo prompt card with 3–4 keywords; after learner response, Examiner asks up to `TEIL2_FOLLOWUP_QUESTIONS` (default `2`) follow-up questions.
  - **TEIL3:** Collaborative scheduling scenario from 6 original sets; user sees only `user_schedule`, Partner sees `partner_schedule` (overlapping free slots validated at startup), up to `TEIL3_MAX_USER_TURNS` (default `4`).
- **Voice selection & live transcript:** Seeded random voice assignment (`voices.py`) pairs Examiner & Partner without sharing a voice, matches persona names (`Anna/Lena/Marie` vs `Lukas/Jonas/Felix` vs neutral) and German prompts to gender. Browser `LiveSpeechRecognizer` (`de-DE`) streams non-scored `interim` preview; Silero VAD (`3000 ms` `redemptionMs`) segments speech into 16 kHz mono WAV uploaded to `/ws/exam` -> Groq Whisper STT (`user_final`), with automatic mic-muting while bots think/speak and a typed text fallback (`Type instead`).
- **Talk-share rule & report:** `TalkShareTracker` tracks word share per part; when below `MIN_USER_TALK_SHARE` (`0.4`), injects `LOW_TALK_SHARE_NUDGE` and flags it. `generate_report` calls LLM in JSON mode (1 retry + fallback), returning `task_fulfilment` (`1–5`), `language` (`1–5`), `pronunciation` (`score: null`, `"Not assessed in this version"`), up to 3 spoken-only mistakes (`filter_spoken_mistakes` strips comma/spacing/case STT artifacts), 5 practice phrases, and talk-share stats.

### Lesen (`backend/app/attempts.py`, `frontend/src/components/LesenPlayer.tsx`)
- **Structure (20 items, 4 Teile):** Teil 1 newspaper article (`5` a/b/c items), Teil 2 notice board (`5` a/b/c items), Teil 3 private email (`5` a/b/c items), Teil 4 `6` ads (`a–f`) matched to `5` people + `X` (no match; each letter usable once).
- **Modes & timer:** `practice` (count-up elapsed clock, per-item correctness + rationale on submit) and `exam` / `mock` (30m countdown via `EXAM_TIMER_LESEN_MIN`, auto-submit at `00:00`, amber urgent pulse at `<= 5 min` (`sp-timer-urgent`), keys/rationales hidden).
- **Interactions:** Split passage/question pane for Teile 1–3; Teil 4 supports tap/click-to-select ad then tap person card, desktop HTML drag-and-drop, `<select>` dropdown, and keyboard shortcuts (`A–F`, `X`, `Backspace`/`Delete`, `Enter`/`Space`). Debounced (`350 ms`) autosave to `/api/attempts/{id}/answers`, refresh resume via `#lesen=<id>`.
- **Scoring:** `1` point per item (`0–20` raw × `SCORE_SCALE_FACTOR` `1.25` = `0–25.0` scaled). Reusing an ad `a–f` across multiple Teil 4 items marks those items incorrect (`flag="double_used_ad"`). Wrong/unanswered items log to `mistakes`.

### Hören (`backend/app/attempts.py`, `hoeren_audio.py`, `frontend/src/components/HoerenPlayer.tsx`)
- **Structure (20 items, 4 Teile):** Teil 1 five short announcements (`2` plays each, a/b/c), Teil 2 one dialogue (`1` play, `5` items matched to `9` unique icon+label options `a–i`), Teil 3 five short conversations (`1` play each, `3` icon+label options a/b/c), Teil 4 one radio interview (`2` plays, `5` `richtig`/`falsch` statements).
- **Play-count enforcement & repeat:** Server atomically validates and increments `play_counts_json` on `attempts` inside `GET /api/attempts/{id}/audio/{item_id}`, returning HTTP `403` once `exam`/`mock` limit (`2` for T1/T4, `1` for T2/T3) is reached; `practice` is unlimited. In UI, Teil 1 & Teil 4 offer a countdown repeat timer (`HOEREN_PAUSE_BEFORE_REPEAT_MS=4000`) after first play.
- **Audio synthesis & fallback:** Multi-speaker scripts assign distinct enabled voices per clip (avoiding immediate repeat across consecutive clips when pool allows), synthesize turns via `PiperTTSProvider`, stitch/linearly resample PCM WAVs (`22050 Hz` mono with `HOEREN_PAUSE_BETWEEN_TURNS_MS=600` silence padding, no `ffmpeg`), cache by SHA-256 in `AUDIO_CACHE_DIR`, and return JSON `{mode: "browser_tts", turns, fallback_reason}` if Piper/voices are unavailable so UI speaks sequentially via `speechSynthesis`.

### Schreiben (`backend/app/schreiben.py`, `frontend/src/components/SchreibenPlayer.tsx`)
- **Tasks:** Teil 1 informal SMS (`du`, `20–30` words), Teil 2 semi-formal email (`Sie`, `30–40` words), each with a 3-point checklist and live word counter. In `exam` and `mock` modes, `spellCheck`, `autoCorrect`, and `autoCapitalize` are disabled on `<textarea>` and `30m` timer applies (`EXAM_TIMER_SCHREIBEN_MIN`).
- **Evaluation:** Two-stage evaluation per task:
  1. Deterministic checks: word count range (`under_50_percent`, `too_short`, `within_range`, `over_limit`), greeting regex (`Hallo`, `Liebe`, `Sehr geehrte`, etc.), closing regex (`Viele Grüße`, `Mit freundlichen Grüßen`, `Bis ...`), and `du` vs `Sie` register regex check.
  2. Single strict-JSON LLM call (`evaluate_schreiben_task`, 1 JSON retry + deterministic fallback) wrapping learner text in `<<<LEARNER_TEXT>>> ... <<<END_LEARNER_TEXT>>>`. Evaluates 3 content points (covered + quote), 4 rubric criteria (`task_fulfilment`, `coherence`, `vocabulary`, `structures`, `0.0–2.5` each = `10.0` raw per task), and up to `3` bilingual DE/EN corrections. Word count `< 50%` or `0` content points forces `grade_e_zeroed=True` (`0.0` raw for that task). Practice mode allows per-task draft evaluation (`Check draft`); Exam/Mock evaluate at submission and hide details in `exam` / until mock ends.

### Full A2 Mock Exam (`backend/app/mock_exam.py`, `frontend/src/components/MockExamRunner.tsx`)
- **Flow:** `Lesen (30m)` → Break (`break_hoeren`) → `Hören (30m)` → Break (`break_schreiben`) → `Schreiben (30m)` → Break (`break_sprechen`) → `Sprechen (~15m via /ws/exam?mock_id=...)` → `completed` (100-pt Results).
- **Timers & resume:** Each next written module's `AttemptRow` and timer start only when clicking `"Begin ... Module"` (`POST /api/mock/{id}/next`), preserving break screens across `F5` reload (`#mock=<id>`). Submission inside mock calls `onMockSubmitted` without showing per-module scores/feedback until Sprechen completes (`finalize_mock_exam`).
- **100-pt scoring & pass check:**
  - Written = `lesen.scaled + hoeren.scaled + schreiben.scaled` (max `75`).
  - Oral (`Sprechen` `/25`) = configured by `SPRECHEN_SCORE_FORMULA` from rubric `tf` (`1–5`) + `lang` (`1–5`):
    - `default`: `((tf + lang) / 10.0) * 25.0` (`0–25`; e.g., `3+3 → 15.0`).
    - `conservative`: `((tf + lang) / 10.0) * 20.0` (caps max at `20.0` because pronunciation is unassessed).
  - Pass (`passed=True`): `total >= PASS_TOTAL` (`60`) **AND** `written >= PASS_WRITTEN_MIN` (`45`) **AND** `oral >= PASS_ORAL_MIN` (`15`). UI explicitly labels Sprechen `/25` and total `/100` as rough practice estimates with unassessed pronunciation.

### Dashboard, History & Mistake Bank (`backend/app/progress.py`, `frontend/src/components/Dashboard.tsx`, `History.tsx`)
- **`GET /api/overview`:** Lightweight Lobby summary (`completed_counts`, `latest_scaled_scores`, `unreviewed_mistakes`).
- **`#dashboard` (`Dashboard.tsx`):** Shows gentle practice rhythm (`current_streak_days`, `active_days_last_7`, `last_practice_date`), per-skill score history cards with mini bar sparklines (`scoreMiniBars`), recent completed Full Mock breakdown cards (`View breakdown`), interactive 3D Mistake Flashcards (`Tap to flip`), and interactive `"Retry my mistakes"` quiz (`GET /api/mistakes/retry` key-free -> `POST /api/mistakes/retry` sets `reviewed_at` on mastered items and ticked Schreibens).
- **`#history` (`History.tsx`):** Lists past `sessions` (`Sprechen`) owned by the signed-in `display_name` with `#report=<session_id>` links.

### UI & Animation (`frontend/src/index.css`, `MotionPrimitives.tsx`, `AnimatedExamStage.tsx`)
- **Themes & layout:** CSS variables in `index.css` adapt to light and `@media (prefers-color-scheme: dark)` automatically, with ambient backdrop gradients (`--sp-bg-glow`), distinct color accents per skill (`sky` Lesen, `teal` Hören, `amber` Schreiben, `violet` Sprechen, `indigo` Full Mock, `emerald` Reports), and `44px` minimum interactive heights on buttons/inputs/selects/tabs.
- **Interactive animations:** `.sp-enter` transitions, `.sp-skill-card` lift, `.sp-choice-btn` active press, `.sp-progress-fill` progress bars, `AnimatedCounter` `requestAnimationFrame` score count-up, `.sp-timer-urgent` pulse (`<= 5 min`), `BotAvatar` speaking ring, Web Audio `AnalyserNode` `MicWaveform`, Hören custom SVG progress ring + dancing waveform bars, **3D CSS card flips** on Sprechen Teile 1–3 (`Cards.tsx`) and Mistake flashcards (`Dashboard.tsx`), and **`AnimatedExamStage.tsx`** (animated male/female SVG Examiner & Partner characters matched to `voiceInfo` genders and synced to `BotSpeaker` playback role — **shown only when `mockId` is present**).
- **Reduced motion & a11y:** `prefersReducedMotion()` disables JS counter loops; `@media (prefers-reduced-motion: reduce)` sets `animation: none` and `transition: none` on all animated classes (`sp-enter`, `sp-timer-urgent`, `sp-avatar-speaking`, `sp-wave-bar-auto`, `sp-flip-inner`, `sp-person-bob`, `sp-voice-halo`, `sp-mouth-talk`). Verified with `@axe-core/playwright` across all main screens.

### Auth & Concurrency Limits (`backend/app/auth.py`, `backend/app/limits.py`)
- **Login:** Invite code (`hmac.compare_digest` against `INVITE_CODES`) + non-empty `display_name` (1–40 chars) sets an `itsdangerous.URLSafeTimedSerializer` (`sprechpath-session` salt) signed `HttpOnly`, `SameSite=lax` cookie (`SESSION_COOKIE_NAME`, `SESSION_MAX_AGE_SECONDS=86400`, `COOKIE_SECURE`). No user accounts or passwords.
- **Rate limit:** In-memory sliding-window `LoginRateLimiter` keyed by direct client IP (`LOGIN_RATE_LIMIT_MAX_ATTEMPTS=10` per `60s`), returning HTTP `429` with `Retry-After`.
- **Seat cap:** `SessionLimiter` wraps `asyncio.Semaphore(MAX_CONCURRENT_SESSIONS)` (`3` default); `try_acquire()` checks `locked()` synchronously before acquiring so a 4th concurrent `/ws/exam` connection immediately receives `{type: "error", code: "session_cap_reached", message: "all exam seats are taken, try again in a few minutes"}` and closes with `1013`.

---

## 4. Architecture and How It Works

### Component Diagram

```mermaid
flowchart LR
  User["Learner Browser (React 19 + Silero VAD + Web Speech + Audio)"]
  Vite["Vite Dev Server / Proxy (/api, /ws)"]
  API["FastAPI App (REST + /ws/exam + Auth + Limiter)"]
  SM["ExamSession State Machine & Evaluators (Lesen/Hoeren/Schreiben/Mock)"]
  DB[("SQLite DB (6 Tables, Zero Audio Columns)")]
  Groq["Groq API (Whisper STT + LLM Router + Guard 2)"]
  Piper["Piper Subprocess (piper_worker.py via PIPER_PYTHON)"]
  Cache[("Disk WAV Cache (AUDIO_CACHE_DIR, SHA-256)")]

  User -->|"HTTP Cookies / JSON / Binary WAV WS"| Vite
  Vite --> API
  API --> SM
  SM --> DB
  SM -->|"httpx Async"| Groq
  SM -->|"JSONL stdio"| Piper
  Piper -->|"Writes WAV"| Cache
  API -->|"/api/audio & /audio/{item}"| Cache
```

### Sequence Diagram 1 — Full A2 Mock Exam

```mermaid
sequenceDiagram
  actor L as Learner UI
  participant API as FastAPI (/api/mock & /ws/exam)
  participant DB as SQLite (mock_exams, attempts, sessions)
  participant AI as Groq LLM / Whisper STT / Piper

  L->>API: POST /api/mock
  API->>DB: Create MockExamRow + Lesen AttemptRow (mode=mock, 30m timer)
  API-->>L: {mock_id, stage: "lesen", active_attempt (no keys)}
  L->>API: POST /api/attempts/{lesen_id}/answers (autosave)
  L->>API: POST /api/attempts/{lesen_id}/submit
  API->>DB: Score Lesen (hidden), insert mistakes
  API-->>L: {feedback_hidden: true}
  Note over L: Break screen ("break_hoeren") persists across F5
  L->>API: POST /api/mock/{id}/next
  API->>DB: Create Hoeren AttemptRow (30m timer, play limits)
  Note over L,API: User completes Hoeren -> Break -> Schreiben -> Break
  L->>API: WS /ws/exam?mock_id={id} + start
  API->>DB: Create ExamSessionRow, link sprechen_session_id
  loop Intro -> Teil 1 -> Teil 2 -> Teil 3
    L->>API: Binary WAV (16kHz) or user_text
    API->>AI: STT -> ExamSession -> LLM -> Piper TTS WAV
    API-->>L: bot {role, text, audio_url}
  end
  API->>AI: generate_report (JSON)
  API->>DB: Save ReportRow + finalize_mock_exam (/100 & pass check)
  API-->>L: report + stage "completed"
```

### Sequence Diagram 2 — Hören Audio Clip Request to Playback

```mermaid
sequenceDiagram
  actor L as HoerenPlayer
  participant API as FastAPI GET /api/attempts/{id}/audio/{item_id}
  participant DB as SQLite (attempts.play_counts_json)
  participant Cache as Disk Cache (AUDIO_CACHE_DIR)
  participant Worker as Piper Worker (piper_worker.py)

  L->>API: GET /api/attempts/{id}/audio/{item_id}
  API->>DB: Check ownership & mode limit (exam/mock: T1/T4=2, T2/T3=1)
  alt Limit exceeded
    API-->>L: HTTP 403 Play limit reached
  else Allowed & Piper available
    API->>Cache: Lookup SHA-256 stitched clip WAV
    alt Cache miss
      API->>Worker: Synthesize turns (HOEREN length_scale)
      Worker-->>API: Turn WAV paths
      API->>Cache: Stitch & resample PCM (600ms pause) + enforce AUDIO_CACHE_MAX_MB
    end
    API->>DB: Increment play_counts_json atomically
    API-->>L: HTTP 200 audio/wav FileResponse
  else Piper unavailable / browser TTS
    API->>DB: Increment play_counts_json atomically
    API-->>L: HTTP 200 JSON {mode: "browser_tts", turns}
  end
```

### Internals Summary
- **WebSocket protocol (`/ws/exam`):**
  - Client → Server JSON: `{"type":"start"}`, `{"type":"interim","text":"..."}`, `{"type":"user_text","text":"..."}`, `{"type":"metrics","event":"...","latency_ms":N}`, `{"type":"repeat"}`, `{"type":"skip_card"}`, `{"type":"end"}`; binary frame: 16 kHz RIFF/WAVE bytes (`ws_min_audio_bytes=1024` .. `ws_max_audio_bytes=1572864`).
  - Server → Client JSON: `{"type":"state","part":"...","card":{...}|null,"progress":{...},"talk_share":{...},"voice_info":{...}}`, `{"type":"user_final","text":"..."}`, `{"type":"bot","role":"examiner|partner","text":"...","speak":bool,"audio_url":"..."|null}`, `{"type":"report","session_id":"...","data":{...}}`, `{"type":"error","code":"...","message":"..."}`.
- **Provider layer (`backend/app/providers/`):**
  - Protocols in `base.py` (`STTProvider`, `LLMProvider`, `TTSProvider`, `SafetyProvider`).
  - `GroqLLMRouter` maintains sliding 60s request/token windows (`rpm_limit=30`, `tpm_limit=8000`) and `429` `Retry-After` cooldowns, strips `<think>` blocks, prefers headroom, and falls back across `LLM_MODELS` before returning `llm_fallback_reply`.
  - `GroqSTTProvider` posts WAV + `language=de` + `temperature=0.0` + `STT_PROMPT`; `LocalSTTProvider` raises `NotImplementedError`.
  - `GroqPromptGuard` (`llama-prompt-guard-2-86m`) runs only when `SAFETY_CHECK_ENABLED=true`.
  - `FAKE_PROVIDERS=true` substitutes `FakeSTTProvider`, `FakeLLMProvider`, `FakeSafetyProvider`, and `FakeTTSProvider` (raising `RuntimeError` if `APP_ENV=prod`).
- **Piper worker & cache:** `PiperTTSProvider` keeps `PIPER_PYTHON -u piper_worker.py` open via async stdio JSONL, handles `info`, `preload`, `synth`, restarts dead workers on pipe/EOF failure, and enforces `AUDIO_CACHE_MAX_MB` oldest-first eviction (`audio_cache.py`).
- **Content pipeline:** `app.tools.content generate` calls `CONTENT_MODEL` (`2` attempts on validation failure), runs `check_a2_texts`, passes key-free payloads to `SOLVER_MODEL` blindly, flags mismatches/rule violations as `needs_fix`, writes Markdown review exports (`exports/`), and serves only `approved` items unless `ALLOW_UNAPPROVED_CONTENT=true`.

---

## 5. Module Inventory

### Backend (`backend/app/`)

| File Path | One-Line Purpose |
| --- | --- |
| `backend/app/main.py` | FastAPI app factory, structured logging, lifespan hooks, HTTP routes, and `/ws/exam`. |
| `backend/app/config.py` | `pydantic-settings` configuration loader and repo-relative path resolution. |
| `backend/app/auth.py` | Constant-time invite login, `itsdangerous` session cookies, and IP rate limiter. |
| `backend/app/limits.py` | Non-blocking `asyncio.Semaphore` seat cap (`SessionLimiter`) and friendly errors. |
| `backend/app/db.py` | SQLAlchemy 2 engine, 6 ORM tables (zero audio columns), and session/overview helpers. |
| `backend/app/exam.py` | Sprechen `CardBank` schema/loader, `TalkShareTracker`, brevity post-check, and `ExamSession`. |
| `backend/app/prompts.py` | German/English prompt strings for Sprechen, report, content gen/solver, and Schreiben grading. |
| `backend/app/report.py` | Sprechen `ExamReport` schema, JSON retry/fallback, and `filter_spoken_mistakes`. |
| `backend/app/content_bank.py` | Schemas (`LesenSet`, `HoerenSet`, `SchreibenSet`), A2 checks, approval loader, key stripper. |
| `backend/app/attempts.py` | Attempt creation, autosave, `score_lesen`/`score_hoeren`, atomic Hören plays, mistake logging. |
| `backend/app/schreiben.py` | Schreiben deterministic checks (word limits, greeting/closing, register) and LLM rubric grader. |
| `backend/app/mock_exam.py` | 4-module mock lifecycle, break transitions, `/25` Sprechen mapping, `/100` pass scoring. |
| `backend/app/progress.py` | Progress dashboard aggregation, gentle UTC streak calculation, and Mistake Bank retry logic. |
| `backend/app/voices.py` | `VOICES_DIR` + `voices.json` scanner, `VoiceSpec`, and seeded Sprechen/Hören voice assignment. |
| `backend/app/audio_cache.py` | SHA-256 WAV naming, traversal-safe path validation, and `AUDIO_CACHE_MAX_MB` cleanup. |
| `backend/app/piper_worker.py` | Long-lived `PIPER_PYTHON` JSONL stdio worker caching loaded ONNX voices. |
| `backend/app/hoeren_audio.py` | Pure-Python multi-speaker 16-bit PCM WAV resampler and stitcher with turn silence. |
| `backend/app/providers/base.py` | `STTProvider`, `LLMProvider`, `TTSProvider`, `SafetyProvider` protocols and DTOs. |
| `backend/app/providers/__init__.py` | Config-driven provider factories with `FAKE_PROVIDERS=true` in `prod` guard. |
| `backend/app/providers/groq_llm.py` | `GroqLLMRouter` (headroom + `429`/timeout fallback) and `GroqPromptGuard`. |
| `backend/app/providers/groq_stt.py` | `GroqSTTProvider` multipart WAV transcription client (`httpx`). |
| `backend/app/providers/tts_browser.py` | `BrowserTTSProvider` returning `speak_in_browser=True`. |
| `backend/app/providers/tts_piper.py` | Async `PiperTTSProvider` managing worker lifecycle, caching, preload, and timeouts. |
| `backend/app/providers/stt_local.py` | `NotImplementedError` stub for future local `faster-whisper` STT. |
| `backend/app/providers/fakes.py` | Deterministic offline fake LLM/STT/Safety/TTS providers for tests and E2E. |

### Backend CLI Tools (`backend/app/tools/`)

| Command (from `backend/`) | Purpose |
| --- | --- |
| `python -m app.tools.check_providers` | Sends one German prompt to every `LLM_MODELS` entry and a `0.5s` tone WAV to `STT_MODEL`. |
| `python -m app.tools.content generate <mod> <set> [--teil N] [--overwrite]` | Generates module items via `CONTENT_MODEL`, runs A2 checks + blind `SOLVER_MODEL`, saves JSON. |
| `python -m app.tools.content export-review <mod> <set>` | Writes human-readable review Markdown into `exports/`. |
| `python -m app.tools.content approve <item_id...>` | Marks listed item IDs `"approved"`. |
| `python -m app.tools.content reject <item_id> --reason "..."` | Marks item `"rejected"` and appends rejection reason to `flags`. |
| `python -m app.tools.content render-audio <set_id> [--seed N]` | Pre-synthesizes all clips for a Hören set into `AUDIO_CACHE_DIR`. |
| `python -m app.tools.content status` | Prints `total`, `approved`, `machine_checked`, `needs_fix`, `draft`, `rejected` counts per set. |
| `python -m app.tools.voices list` | Lists discovered `.onnx` voices with `voices.json` metadata and base scale. |
| `python -m app.tools.voices audition [--text "..."]` | Synthesizes one sample WAV per voice into `audio_cache/audition/`. |

### Frontend (`frontend/src/` & E2E)

| File Path | One-Line Purpose |
| --- | --- |
| `frontend/src/main.tsx` | React 19 `<StrictMode>` mount entrypoint importing `index.css`. |
| `frontend/src/App.tsx` | Root shell, suite header, auth check, hash routing (`#mock=`, `#lesen=`, `#hoeren=`, `#schreiben=`, `#report=`, `#dashboard`, `#history`). |
| `frontend/src/index.css` | Tailwind v4 import, light/dark CSS variables, 3D flips, keyframes, `44px` targets, reduced-motion rules. |
| `frontend/src/lib/ws.ts` | Shared TypeScript API/WS interfaces and `<StrictMode>`-safe `ExamSocket` client. |
| `frontend/src/lib/audio.ts` | `encodeWav` (16 kHz mono PCM), mic error classifier, Silero `MicVAD` (`3000ms`), and `AnalyserNode` meter. |
| `frontend/src/lib/speech.ts` | `LiveSpeechRecognizer` (`SpeechRecognition`, `de-DE`) and queued `BotSpeaker` (WAV `<audio>` + `speechSynthesis` fallback). |
| `frontend/src/lib/motion.ts` | `prefersReducedMotion()` media query helper. |
| `frontend/src/components/Login.tsx` | Invite code and display name login form with alert banner. |
| `frontend/src/components/Consent.tsx` | Adults 18+ confirmation and privacy notice before entering Lobby. |
| `frontend/src/components/Lobby.tsx` | Home hub with Full Mock card, Progress & Mistake Bank strip, and 4 color-coded skill cards. |
| `frontend/src/components/LesenPlayer.tsx` | Split-pane Lesen UI, 30m timer, Teil 4 click/drag/keyboard/`<select>` matching, Practice/Exam results. |
| `frontend/src/components/HoerenPlayer.tsx` | Listening UI with SVG progress ring, waveform bars, play-count dots, repeat timer, icon+label T2/T3. |
| `frontend/src/components/SchreibenPlayer.tsx` | SMS/Email editor, 3-point checklist, live word counter, disabled exam spellcheck, bilingual rubric results. |
| `frontend/src/components/ExamRoom.tsx` | Sprechen WebSocket room, VAD mic controls, text fallback, latent latency logging, standalone vs Full Mock stage. |
| `frontend/src/components/Cards.tsx` | Sprechen Intro, Teil 1–3 interactive 3D flip cards, schedule table, and talk-share summary. |
| `frontend/src/components/Transcript.tsx` | Auto-scrolling Sprechen transcript bubbles and grey interim speech preview. |
| `frontend/src/components/Report.tsx` | Persisted Sprechen report view with disclaimer, rubrics, filtered mistakes, phrases, and turns. |
| `frontend/src/components/History.tsx` | Past Sprechen sessions list and report launcher. |
| `frontend/src/components/MockExamRunner.tsx` | Full 4-module exam stepper, persistent break screens, Sprechen launch, and 100-pt practice results. |
| `frontend/src/components/Dashboard.tsx` | Skill trend bars, recent mocks, gentle streak, 3D mistake flashcards, and mistake-retry quiz. |
| `frontend/src/components/ui/MotionPrimitives.tsx` | Reusable `ProgressBar`, `AnimatedCounter`, `BotAvatar`, and `MicWaveform`. |
| `frontend/src/components/ui/AnimatedExamStage.tsx` | Gender-matched animated Examiner & Partner SVG characters for Full Mock Sprechen only. |
| `frontend/playwright.config.ts` & `frontend/e2e/exam.spec.ts` | Isolated E2E runner (`8001`/`5174`, `FAKE_PROVIDERS=true`) and 7 Playwright + Axe tests. |

---

## 6. API Reference (`backend/app/main.py`)

| Method / Proto | Path | Auth | Purpose | Main Request / Response Fields |
| --- | --- | --- | --- | --- |
| `GET` | `/api/health` | Public | Liveness / env check | Resp: `{status, message: "backend OK", env}` |
| `POST` | `/api/login` | Public (IP limit) | Validate invite, set cookie | Req: `{invite_code, display_name}` → Resp: `{display_name}` |
| `POST` | `/api/logout` | Public | Clear session cookie | Resp: `{status: "ok"}` |
| `GET` | `/api/me` | Cookie | Verify active session | Resp: `{display_name}` |
| `GET` | `/api/modules` | Cookie | List servable sets | Resp: `{modules: {lesen, hoeren, schreiben}, allow_unapproved}` |
| `POST` | `/api/attempts` | Cookie | Start written/listening run | Req: `{module, set_id?, mode}` → Resp: `{attempt_id, ..., payload, hoeren_meta?}` |
| `GET` | `/api/attempts/{id}` | Cookie (owner) | Resume attempt or result | Resp: `AttemptStateResponse` (`answers`, `remaining_seconds`, `evaluations?`, `result?`) |
| `POST` | `/api/attempts/{id}/answers` | Cookie (owner) | Autosave in-progress answers | Req: `{answers}` → Resp: `{status: "saved", answered}` |
| `POST` | `/api/schreiben/{id}/evaluate` | Cookie (owner) | Evaluate 1 Schreiben task | Req: `{task_id, text}` → Resp: `{evaluation}` (`409` if already submitted) |
| `POST` | `/api/attempts/{id}/submit` | Cookie (owner) | Score & close attempt | Req: `{answers?}` → Resp: `{raw_score, scaled_score, feedback_hidden, items\|tasks}` |
| `GET` | `/api/attempts/{id}/audio/{item_id}` | Cookie (owner) | Serve Hören audio clip | Resp: WAV `FileResponse` or JSON `{mode: "browser_tts", turns}` (`403` on limit) |
| `GET` | `/api/audio/{filename:path}` | Cookie | Serve cached Sprechen WAV | Validates SHA-256 hex `.wav` only; Resp: `audio/wav` `FileResponse` |
| `GET` | `/api/overview` | Cookie | Home hub summary | Resp: `{completed_counts, latest_scaled_scores, unreviewed_mistakes}` |
| `POST` | `/api/mock` | Cookie | Start 4-module mock exam | Resp: `MockExamState` (`stage: "lesen"`, `active_attempt`, `module_statuses`) |
| `GET` | `/api/mock/{id}` | Cookie (owner) | Read mock state or result | Resp: `MockExamState` (`stage`, `active_attempt?`, `result?`) |
| `POST` | `/api/mock/{id}/next` | Cookie (owner) | Start next mock module | Resp: `MockExamState` (`hoeren` or `schreiben` attempt initialized) |
| `GET` | `/api/progress` | Cookie | Progress & mistake bank | Resp: `{skills, recent_mocks, streak, mistakes, sprechen_formula}` |
| `GET` | `/api/mistakes/retry` | Cookie | Key-free retry items | Query `?limit=12` (clamped `1–25`) → Resp: `{items, count}` |
| `POST` | `/api/mistakes/retry` | Cookie | Grade & mark reviewed | Req: `{answers, reviewed_ids}` → Resp: `{graded_count, correct_count, results}` |
| `GET` | `/api/sessions` | Cookie | Past Sprechen sessions | Resp: `{sessions: [{id, display_name, started_at, ended_at, status, has_report}]}` |
| `GET` | `/api/sessions/{id}/report` | Cookie (owner) | Sprechen report & turns | Resp: `{session, report, turns}` |
| `WS` | `/ws/exam` | Cookie (+ cap `3`) | Run Sprechen session | Query optional `?mock_id=`; JSON messages + binary WAV frames |

---

## 7. Data Model & Migrations

### Alembic Migrations (`backend/alembic/versions/`)

1. `0001_initial` (`<base>`) — Creates `sessions`, `turns`, `reports`.
2. `0002_attempts_and_mistakes` (`0001_initial`) — Creates `attempts`, `mistakes`.
3. `0003_session_voices` (`0002_attempts_and_mistakes`) — Adds `voice_seed`, `voice_assignment_json` to `sessions`.
4. `0004_attempt_play_counts` (`0003_session_voices`) — Adds `play_counts_json` to `attempts`.
5. `0005_attempt_evaluations` (`0004_attempt_play_counts`) — Adds `evaluations_json` to `attempts`.
6. `0006_mock_exams` (`0005_attempt_evaluations`, **head**) — Creates `mock_exams` + `ix_mock_exams_user_display_name`.

### Tables (`backend/app/db.py`)

- **`sessions`**: `id` (PK, `str(36)`), `display_name` (indexed `str(64)`), `started_at` (TZ DateTime), `ended_at` (nullable), `status` (`str(32)`), `voice_seed` (nullable `int`), `voice_assignment_json` (nullable `Text`).
- **`turns`**: `id` (PK auto `int`), `session_id` (`FK -> sessions.id` `ON DELETE CASCADE`, indexed), `part` (`str(16)`), `speaker` (`str(16)`), `text` (`Text`), `source` (`str(16)`, check `IN ('stt', 'interim', 'bot')`), `created_at` (TZ DateTime).
- **`reports`**: `session_id` (PK & `FK -> sessions.id` `ON DELETE CASCADE`), `json` (`Text`), `created_at` (TZ DateTime).
- **`attempts`**: `id` (PK `str(36)`), `user_display_name` (indexed `str(64)`), `module` (`str(16)`), `set_id` (`str(32)`), `mode` (`str(16)`, check `IN ('practice', 'exam', 'mock')`), `started_at`, `finished_at`, `raw_score` (`Float`), `scaled_score` (`Float`), `answers_json` (`Text`), `voice_assignment_json` (`Text`), `play_counts_json` (`Text`), `evaluations_json` (`Text`), `status` (`str(32)`).
- **`mistakes`**: `id` (PK auto `int`), `user_display_name` (indexed `str(64)`), `module` (`str(16)`), `item_id` (`str(64)`), `user_answer` (`Text`), `correct_answer` (`Text`), `rationale` (`Text`), `created_at` (TZ DateTime), `reviewed_at` (nullable TZ DateTime).
- **`mock_exams`**: `id` (PK `str(36)`), `user_display_name` (indexed `str(64)`), `started_at`, `finished_at`, `lesen_attempt_id` (`str(36)`), `hoeren_attempt_id` (`str(36)`), `schreiben_attempt_id` (`str(36)`), `sprechen_session_id` (`str(36)`), `total_score` (`Float`), `passed` (`Boolean`), `breakdown_json` (`Text`).

**Explicitly NOT stored in DB:** Zero `BLOB`, `bytes`, WAV, or raw user audio columns exist anywhere. Only text transcripts, answers, evaluation JSONs, voice metadata JSONs, and play counts are persisted.

---

## 8. Content

### Actual Content Status (`python -m app.tools.content status`)

| Module / File | Total | Approved | Machine Checked | Needs Fix | Draft | Rejected |
| --- | --- | --- | --- | --- | --- | --- |
| `lesen/set1.json` .. `set3.json` (3 sets) | `20` each (`60`) | `20` each (`60`) | `0` | `0` | `0` | `0` |
| `hoeren/set1.json` .. `set3.json` (3 sets) | `20` each (`60`) | `20` each (`60`) | `0` | `0` | `0` | `0` |
| `schreiben/set1.json` .. `set3.json` (3 sets) | `2` each (`6`) | `2` each (`6`) | `0` | `0` | `0` | `0` |
| `a2_cards.json` (Sprechen bank) | `12` T1, `10` T2, `6` T3 | N/A (validated by `CardBank`) | — | — | — | — |

### Schemas, A2 Limits & Workflow
- **Schemas (`content_bank.py`):** `LesenSet` (`LesenTeilPassage` T1–3, `LesenTeil4` T4 enforcing unique `a..f` ads and at-most-once non-`X` keys), `HoerenSet` (`HoerenTeil1`..`HoerenTeil4`, enforcing `a..i` unique keys in T2), `SchreibenSet` (`SchreibenTask` enforcing `sms/du/20-30` T1 and `email/Sie/30-40` T2).
- **A2 checks (`check_a2_texts`):** Average sentence words `<= A2_MAX_AVG_SENTENCE_WORDS` (`14.0`), per-sentence hard max `<= A2_MAX_SENTENCE_WORDS` (`20`), and regex disallow list (`A2_BANNED_PATTERNS`: `wäre|hätte|könnte|müsste|sollte|dürfte`, `würde <non-gern>`, `worden`).
- **Workflow CLIs:** `generate` -> `export-review` -> manual edits / `approve` or `reject` -> `status`. `ALLOW_UNAPPROVED_CONTENT=false` enforces serving `approved` items only.

---

## 9. Voices and Audio

- **Installed `.onnx` voices in `voices/`:**
  - `de_DE-kerstin-medium.onnx` (`63.2 MB`, `sample_rate=22050`, `base_length_scale=1.0`)
  - `de_DE-ramona-low.onnx` (`63.1 MB`, `sample_rate=16000`, `base_length_scale=1.0`)
  - `de_DE-thorsten-medium.onnx` (`63.2 MB`, `sample_rate=22050`, `base_length_scale=1.0`)
- **`backend/content/voices.json`:** `de_DE-kerstin-medium` (`gender: "female"`, `"Kerstin (Female)"`), `de_DE-ramona-low` (`gender: "female"`, `"Ramona (Female)"`), `de_DE-thorsten-medium` (`gender: "male"`, `"Thorsten (Male)"`), all `enabled: true`, `length_scale: null`.
- **Piper runtime:** `.venv-piper` has `piper-tts==1.9.2`. Speed scales (`length_scale` direction verified in `piper_worker.py` as `higher_is_slower`): `PIPER_LENGTH_SCALE_HOEREN=1.2`, `PIPER_LENGTH_SCALE_SPEAKING=1.1`.
- **Selection rules (`voices.py`):**
  - *Sprechen:* Seeded `random.Random(seed)` chooses 2 distinct voices (`examiner_voice != partner_voice`); persona name & prompt (`Frau/Herr Weber`, `Anna/Lena/Marie` vs `Lukas/Jonas/Felix` vs neutral) follow assigned gender. With 1 voice enabled, Examiner uses Piper and Partner falls back to browser TTS.
  - *Hören:* Dialogue speakers within a clip never share a voice when pool allows; gender (`female`/`male`) matched when unused voices exist, otherwise degrades with warning; avoids repeating voices from immediately preceding clip.
- **Fallback behavior:** If `PIPER_PYTHON` is empty/missing/broken or `VOICES_DIR` has no valid `.onnx+.onnx.json` pairs, `PiperTTSProvider.start()` sets `available=False` and logs `unavailable_reason`; Sprechen sends `audio_url: null` (UI speaks via `speechSynthesis` and displays `fallback_reason`), and Hören `/audio/{item_id}` returns `JSONResponse({mode: "browser_tts", turns})`.
- **Latency figures:**
  - *Documented Phase 1 Groq baseline (`docs/draft1.md`, pre-Phase 2):* `check_providers` logged `504–869 ms` LLMs and `270 ms` STT.
  - *Observed Playwright E2E logs (`FAKE_PROVIDERS=true`, this run):* Turn latencies `67–522 ms`, client reply start `189–1258 ms`.
  - `UNVERIFIED:` End-to-end **real** Piper TTS latency on Sprechen (target `< 1.5s` warm) and real Groq Whisper latency in Full Exam could not be measured in this read-only run because live Groq/Piper synthesis was not invoked.

---

## 10. Configuration

Every key defined in `backend/app/config.py` (`Settings`) and `.env.example`, plus frontend `VITE_*` vars (`frontend/src/lib/audio.ts`, `frontend/vite.config.ts`):

| Key | Default | Module(s) Reading It | Required? | Purpose |
| --- | --- | --- | --- | --- |
| `APP_ENV` | `dev` | `main.py`, `providers/__init__.py` | No | `dev` / `test` / `prod` logging & safety mode |
| `SECRET_KEY` | `change-me` | `auth.py`, `main.py` | **Prod** | HMAC cookie signing key |
| `INVITE_CODES` | `code1,code2,code3` | `main.py`, `auth.py` | **Prod** | Allowed invite login codes |
| `SESSION_COOKIE_NAME` | `sprechpath_session` | `auth.py`, `main.py` | No | Signed cookie name |
| `SESSION_MAX_AGE_SECONDS` | `86400` | `auth.py`, `main.py` | No | Cookie TTL (`24h`) |
| `COOKIE_SECURE` | `false` | `main.py` | Prod HTTPS | Set cookie `Secure` flag |
| `LOGIN_RATE_LIMIT_MAX_ATTEMPTS` | `10` | `main.py` | No | Login attempts allowed per IP window |
| `LOGIN_RATE_LIMIT_WINDOW_SECONDS` | `60` | `main.py` | No | Login rate-limit window seconds |
| `MAX_CONCURRENT_SESSIONS` | `3` | `main.py`, `limits.py` | No | Max concurrent `/ws/exam` seats |
| `DATABASE_URL` | `sqlite:///./sprechpath.db` | `main.py`, `alembic/env.py` | No | SQLAlchemy SQLite URL |
| `GROQ_API_KEY` | `""` | `groq_llm.py`, `groq_stt.py`, `content.py` | **Live AI** | Groq bearer token (`check_providers` / live mode) |
| `GROQ_BASE_URL` | `https://api.groq.com/openai/v1` | `groq_llm.py`, `groq_stt.py` | No | OpenAI-compatible Groq base URL |
| `STT_PROVIDER` | `groq` | `providers/__init__.py` | No | `groq` or `local` (stub) |
| `STT_MODEL` | `whisper-large-v3-turbo` | `groq_stt.py` | No | Groq Whisper model ID |
| `STT_LANGUAGE` | `de` | `groq_stt.py` | No | Transcription language hint |
| `STT_TEMPERATURE` | `0.0` | `groq_stt.py` | No | Whisper sampling temperature |
| `STT_PROMPT` | Goethe A2 context | `groq_stt.py` | No | Vocabulary bias prompt for Whisper |
| `STT_TIMEOUT_SECONDS` | `20` | `groq_stt.py` | No | STT HTTP timeout |
| `LLM_MODELS` | `openai/gpt-oss-120b,openai/gpt-oss-20b,qwen/qwen3.8-27b` | `groq_llm.py` | No | Round-robin free model pool |
| `LLM_MAX_RETRIES` | `2` | `groq_llm.py` | No | Fallback retries across pool |
| `LLM_TIMEOUT_SECONDS` | `20` | `groq_llm.py` | No | LLM HTTP timeout |
| `LLM_MAX_HISTORY_TURNS` | `8` | `exam.py` | No | Conversation history window |
| `LLM_RPM_LIMIT` / `LLM_TPM_LIMIT` | `30` / `8000` | `groq_llm.py` | No | Headroom tracking limits |
| `LLM_MAX_TOKENS` / `LLM_TEMPERATURE` | `256` / `0.4` | `exam.py` | No | Dialogue reply budget/sampling |
| `LLM_FALLBACK_REPLY` | `Entschuldigung, können Sie das bitte wiederholen?` | `groq_llm.py` | No | Safe German fallback text |
| `TTS_PROVIDER` | `browser` | `providers/__init__.py`, `main.py` | No | `browser` or `piper` |
| `TTS_VOICE_LANG` | `de-DE` | `config.py` (stored) | No | Default TTS language code |
| `SAFETY_CHECK_ENABLED` / `SAFETY_MODEL` / `SAFETY_TIMEOUT_SECONDS` | `false` / `meta-llama/llama-prompt-guard-2-86m` / `10` | `main.py`, `groq_llm.py` | No | Optional Llama Prompt Guard 2 check |
| `MIN_USER_TALK_SHARE` | `0.4` | `exam.py`, `report.py`, `main.py` | No | Minimum user word share threshold |
| `MAX_WORDS_PER_BOT_TURN` / `MAX_WORDS_PER_BOT_SENTENCE` | `25` / `15` | `exam.py` | No | Bot turn A2 brevity caps |
| `WS_MAX_TEXT_CHARS` / `WS_MIN_AUDIO_BYTES` / `WS_MAX_AUDIO_BYTES` | `1000` / `1024` / `1572864` | `main.py` | No | WS text and WAV size bounds |
| `CARD_BANK_PATH` | `content/a2_cards.json` | `main.py`, `exam.py` | No | Sprechen card bank JSON path |
| `TEIL1_CARDS_PER_SIDE` / `TEIL2_FOLLOWUP_QUESTIONS` / `TEIL3_MAX_USER_TURNS` | `4` / `2` / `4` | `exam.py` | No | Sprechen state transition counts |
| `REPORT_MAX_TOKENS` / `REPORT_TEMPERATURE` | `1024` / `0.2` | `report.py`, `schreiben.py` | No | Report & Schreiben JSON budgets |
| `LOG_TRANSCRIPTS_AT_INFO` | `true` | `main.py` | No | Forced off when `APP_ENV=prod` |
| `CORS_ORIGINS` | `http://localhost:5173` | `main.py` | No | Allowed CORS origins |
| `BACKEND_HOST` / `BACKEND_PORT` | `127.0.0.1` / `8000` | `config.py` | No | Dev bind settings |
| `ALLOW_UNAPPROVED_CONTENT` | `false` | `content_bank.py`, `main.py` | No | Serves non-approved items only if `true` |
| `CONTENT_DIR` / `EXPORTS_DIR` | `./backend/content` / `./exports` | `content_bank.py`, `tools/content.py`, `progress.py` | No | Module JSON & review Markdown folders |
| `CONTENT_MODEL` / `SOLVER_MODEL` | `openai/gpt-oss-120b` / `qwen/qwen3.8-27b` | `tools/content.py` | No | Generator and blind solver model IDs |
| `CONTENT_MAX_TOKENS` / `CONTENT_TEMPERATURE` / `SOLVER_TEMPERATURE` | `2048` / `0.5` / `0.0` | `tools/content.py` | No | Content generation LLM params |
| `A2_MAX_AVG_SENTENCE_WORDS` / `A2_MAX_SENTENCE_WORDS` / `A2_BANNED_PATTERNS` | `14.0` / `20` / 3 regexes | `content_bank.py` | No | A2 readability and grammar rules |
| `VOICES_DIR` / `VOICES_CONFIG` | `./voices` / `./backend/content/voices.json` | `voices.py` | No | Local Piper models and metadata |
| `PIPER_PYTHON` | `""` | `providers/tts_piper.py` | For Piper | Python binary inside isolated Piper venv |
| `PIPER_LENGTH_SCALE_HOEREN` / `PIPER_LENGTH_SCALE_SPEAKING` / `PIPER_TIMEOUT_SECONDS` | `1.2` / `1.1` / `15` | `tts_piper.py`, `hoeren_audio.py`, `voices.py` | No | Context speaking speeds & RPC timeout |
| `PARTNER_NAMES_FEMALE` / `MALE` / `NEUTRAL` | `Anna,Lena,Marie` / `Lukas,Jonas,Felix` / `Alex,Kim,Robin` | `voices.py` | No | Gender-matched partner names |
| `EXAMINER_NAME_FEMALE` / `MALE` / `NEUTRAL` | `Frau Weber` / `Herr Weber` / `Weber` | `voices.py`, `exam.py` | No | Gender-matched examiner names |
| `AUDIO_CACHE_DIR` / `AUDIO_CACHE_MAX_MB` | `./audio_cache` / `500` | `audio_cache.py`, `tts_piper.py`, `hoeren_audio.py` | No | WAV disk cache directory & LRU limit |
| `HOEREN_PAUSE_BETWEEN_TURNS_MS` / `HOEREN_PAUSE_BEFORE_REPEAT_MS` | `600` / `4000` | `hoeren_audio.py`, `attempts.py` | No | Silence between turns & repeat UI pause |
| `EXAM_TIMER_LESEN_MIN` / `HOEREN_MIN` / `SCHREIBEN_MIN` | `30` / `30` / `30` | `attempts.py` | No | Exam/Mock countdown durations |
| `PASS_TOTAL` / `PASS_WRITTEN_MIN` / `PASS_ORAL_MIN` | `60` / `45` / `15` | `mock_exam.py` | No | Full Mock pass thresholds |
| `SCORE_SCALE_FACTOR` | `1.25` | `attempts.py` | No | Written raw-to-25 multiplier |
| `SPRECHEN_SCORE_FORMULA` | `default` | `mock_exam.py`, `progress.py` | No | `default` (`*25`) or `conservative` (`*20`) |
| `FAKE_PROVIDERS` | `false` | `providers/__init__.py`, `main.py` | No | E2E/test deterministic fakes (forbidden in `prod`) |
| `VITE_VAD_REDEMPTION_MS` | `3000` | `frontend/src/lib/audio.ts` | No | Silence pause before VAD cuts utterance |
| `VITE_PORT` / `VITE_API_PROXY_TARGET` / `VITE_WS_PROXY_TARGET` | `5173` / `127.0.0.1:8000` | `frontend/vite.config.ts` | No | Vite dev server & E2E proxy target |

---

## 11. Tech Stack and Versions

- **Active Runtimes Observed:** `Python 3.14.7` (note `pyproject.toml` specifies `requires-python >= 3.12`), `Node.js v24.20.0`, `npm 11.19.0`, `piper-tts 1.9.2` (in `.venv-piper`).
- **Backend Pinned Dependencies (`backend/requirements.txt` + `requirements-dev.txt`):**
  - `fastapi==0.165.2`, `starlette==1.10.0`, `uvicorn==0.55.0`, `websockets==17.4`, `anyio==4.16.0`
  - `pydantic==2.14.4`, `pydantic-settings==2.16.4`, `pydantic_core==2.50.5`, `python-dotenv==1.2.4`
  - `SQLAlchemy==2.1.10`, `alembic==1.20.1`, `httpx==0.29.0`, `itsdangerous==2.2.0`
  - Dev/Test: `pytest==9.2.0`, `pytest-asyncio==1.5.0`
- **Frontend Locked Versions (`frontend/package-lock.json`):**
  - `react` `19.3.1`, `react-dom` `19.3.1`, `@ricky0123/vad-web` `0.0.31`, `onnxruntime-web` `1.31.1`
  - `vite` `6.4.6`, `typescript` `5.8.3`, `tailwindcss` `4.3.5`, `@tailwindcss/vite` `4.3.5`, `vite-plugin-static-copy` `2.3.2`
  - `vitest` `3.2.7`, `eslint` `9.39.5`, `@playwright/test` `1.66.1`, `@axe-core/playwright` `4.14.1`

---

## 12. Tests

### Backend `pytest` Suite (`backend/tests/` — 71/71 Passed Now)
- `test_auth.py` (**6**): login cookie, invalid code rejection, blank name, tampered cookie, logout, per-IP rate limit (`429`).
- `test_cards.py` (**4**): `a2_cards.json` counts (`>=12`/`10`/`6`), seeded picks, overlap & minimum validation.
- `test_content_lint_and_hardening.py` (**5**): `FAKE_PROVIDERS=true` in `prod` rejection, A2 lint + `ALLOW_UNAPPROVED_CONTENT=false` completeness + no placeholder icons, `voices.json` calibrated genders + role variety, API zero key/script leaks, FakeTTS WAV serving & missing Piper/voices fallback.
- `test_content_pipeline.py` (**5**): Lesen/Hören/Schreiben schemas, A2 checks, blind solver mismatch flagging, `ALLOW_UNAPPROVED_CONTENT` gate, Hören public payload stripping.
- `test_exam.py` (**5**): Full 16-turn state transitions, low-talk-share nudge, A2 post-check retry/trim, skip/end/repeat, role tag stripping.
- `test_hardening.py` (**2**): `APP_ENV=prod` log redaction, STT/LLM `503` outages + oversized audio survival.
- `test_health.py` (**2**): `/api/health` readiness, CSV env parsing.
- `test_hoeren.py` (**5**): Alembic `0004`, gender-matched speaker voices, mixed-rate PCM stitching, scoring edge cases, exam/mock play limits vs unlimited practice.
- `test_lesen.py` (**3**): Alembic `0002`, Lesen Teil 4 `X`/unanswered/double-used scoring, attempt lifecycle & mistake capture.
- `test_limits.py` (**5**): Semaphore cap/release, WS auth, 4th concurrent session `1013` refusal.
- `test_mock_and_progress.py` (**4**): Alembic `0006`, Sprechen `/25` formulas (`default`/`conservative`), 4-module mock + F5 resume + dashboard + mistake retry, oral/written minimum pass boundaries.
- `test_providers.py` (**7**): Headroom routing, `429` cooldown/fallback, timeout fallback, Groq STT mock, Prompt Guard flag, local/Piper stubs, `build_test_wav`.
- `test_report_and_db.py` (**6**): Alembic `0001`, report JSON retry & outage fallback, user-scoped REST history, `filter_spoken_mistakes`, `/api/overview`.
- `test_schreiben.py` (**4**): Alembic `0005`, deterministic word-range/`du`/`Sie`/register checks, prompt-injection delimiter wrap + JSON retry/fallback, API good vs weak scores.
- `test_voices_and_piper.py` (**4**): Alembic `0003`, never-share voice pairing + seed reproducibility, WAV cache hit/LRU eviction & fake worker restart, `/api/audio` auth & traversal rejection.
- `test_ws_exam.py` (**4**): Full text WS exam, malformed/oversized/unsafe WS handling, binary WAV upload, latency logs.

### Frontend Unit, Type-Check, Lint, Build & E2E (All Passed Now)
- **Vitest (`npm.cmd run test` -> `vitest run src`):** **4 passed** (`audio.test.ts`: 2 tests; `MotionPrimitives.test.ts`: 2 tests).
- **`npm.cmd run typecheck` (`tsc -b --noEmit`):** **0 errors**.
- **`npm.cmd run lint` (`eslint .`):** **0 errors / 0 warnings**.
- **`npm.cmd run build` (`tsc -b && vite build`):** Succeeded (`82` modules, `30` VAD files copied; note Vite `> 500 kB` chunk size warning on `832.88 kB` JS bundle).
- **Playwright E2E + Axe (`npm.cmd run e2e`):** **7 passed** (`FAKE_PROVIDERS=true` on isolated `8001` / `5174`, fake media capture with `german_sample.wav`):
  1. Login invite rejection, consent, Lobby header, Axe (`Login`, `Consent`, `Lobby`).
  2. Lesen Exam mode (`Teil 4` click + keyboard `b`/`x`, hidden keys, Axe).
  3. Hören Exam mode (Teil 2 `1`-play enforcement to `0` plays left, Axe).
  4. Schreiben Practice (`24 / 20–30 words` counter, AI rubric & bilingual corrections, Axe).
  5. Sprechen text + fake media voice exam, standalone stage hidden, `MAX_CONCURRENT_SESSIONS=3` refusal on 4th session, Axe.
  6. Full Mock Exam with F5 refresh mid-Lesen & on Break screen, Full-Mock animated Examiner/Partner stage + Axe, `/100` Results + Axe, Dashboard `#dashboard` + mistake flashcard flip + retry quiz + Axe.
  7. Mobile (`375×812`) zero horizontal overflow + `prefers-reduced-motion: reduce`.

---

## 13. Run Instructions (Repo Documented & Observed)

- **Windows Setup (observed working in this task):**
  1. Backend: `Copy-Item .env.example .env` → edit secrets → `cd backend` → `.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt` → `.\.venv\Scripts\alembic.exe upgrade head`.
  2. Frontend: `cd frontend` → `npm.cmd install`.
  3. Run tests: `.\.venv\Scripts\pytest.exe -v` (observed: `71 passed`), `npm.cmd run test` (`4 passed`), `npm.cmd run typecheck`, `npm.cmd run lint`, `npm.cmd run build`, `npm.cmd run e2e` (`7 passed`).
  4. Dev run (`README.md`): `.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000` and `npm.cmd run dev` (`http://localhost:5173`).
- `UNVERIFIED:` Linux/macOS personal laptop setup commands in `README.md`, clean install strictly on `Python 3.12` (current machine uses `3.14.7`), live dev run against real `GROQ_API_KEY` + `.venv-piper` (`TTS_PROVIDER=piper`), and `npx playwright install chromium` execution from a completely fresh clone.

---

## 14. Privacy, Safety and Honesty Features

- **Logging & redaction (`main.py`):** Structured single-line JSON logging; when `APP_ENV=prod` or `LOG_TRANSCRIPTS_AT_INFO=false`, `User turn` logs only `(part, chars)` without spoken text; API keys are never logged.
- **Audio & consent (`Consent.tsx`, `db.py`):** Explicit 18+ confirmation and privacy disclosure explaining Chrome/Edge Web Speech service and Groq audio transcription before Lobby access; zero raw user audio stored in DB or disk (`CACHE` holds only AI-synthesized bot/Hören WAVs).
- **Practice-estimate disclaimers:** Banner in header (`"Practice estimate only, not an official result. Adults (18+) only."`), Lobby, Hören, Report, and Full Mock Results (`"Pronunciation: Not assessed"` and rough estimate formula notice).
- **Prompt-injection & key-leak protection:** Sprechen wraps utterances in `[Teilnehmender sagt]: ...`; Schreiben delimits `<<<LEARNER_TEXT>>> ... <<<END_LEARNER_TEXT>>>` with system refusal instructions; optional Llama Prompt Guard 2 (`SAFETY_CHECK_ENABLED`); `to_public_payload`, `/api/modules`, `/api/mock`, and `/api/mistakes/retry` omit all `answer_key`, `rationale`, `sample_solution`, and Hören `script` fields (verified in `test_content_lint_and_hardening.py`).

---

## 15. Known Limitations & Open Items (Ranked by Impact)

1. **[High] Unverified live browser run with real Piper `.venv-piper` + real Groq (`VERIFY:`):** Real latency (`< 1.5s` Piper Sprechen target), live `Llama Prompt Guard 2` verdict strings, and real end-to-end 4-module Mock against Groq (`README.md`) remain `UNVERIFIED:` under non-fake providers.
2. **[High] Unverified Python `3.12` & personal laptop OS runtime (`VERIFY:`):** All automated runs executed on Windows Python `3.14.7`; clean Linux/macOS / `3.12` setup and `COOKIE_SECURE=true` TLS proxy setup are `UNVERIFIED:`.
3. **[Medium] Unverified official Goethe Schreiben examiner rubric text (`VERIFY:`):** Official `Goethe-Zertifikat A2 Modellsatz` PDF wording/weights were not verified directly; SprechPath assumes equal `2.5` splits across 4 sub-criteria.
4. **[Medium] Single-process in-memory state:** `SessionLimiter`, `LoginRateLimiter`, and `GroqLLMRouter` minute RPM/TPM headroom counters live in process memory (`1` Uvicorn worker assumption; horizontal workers or restarts reset counters).
5. **[Medium] Official format deviation (Hören Teile 2–3):** Uses Unicode emojis + text labels instead of raster photographs (documented in `README.md`).
6. **[Low] Voice gender imbalance (`2` female / `1` male):** `voices/` contains `2` female voices (`kerstin`, `ramona`) and `1` male (`thorsten`), so random pairing yields ~33% female+female and ~67% mixed male+female pairs, zero male+male pairs.
7. **[Low] Documentation & UX minor drift:** `README.md` top line still lists `Phase 2 M9–M11 Complete`; `History.tsx` lists standalone/mock `sessions` (Sprechen) separately from written/mock summaries in `Dashboard.tsx`; `vite build` emits a `> 500 kB` chunk warning (`832.88 kB` single JS bundle).
8. **[Low] Non-Playwright cleanup artifacts:** Test runs create gitignored temp `.db`/`.wav` files in `frontend/e2e/.tmp/`.

---

## 16. Reusable vs. Exam-Specific Parts

| Category | Reusable / Generic Infrastructure | Language-, Level-, or Exam-Specific Parts (`German` / `A2` / `Goethe`) |
| --- | --- | --- |
| **Backend Core & Auth** | `auth.py`, `limits.py`, `config.py`, `audio_cache.py`, `piper_worker.py`, `hoeren_audio.py`, `providers/*`, `db.py` schema | Default prompts, names, banned regexes, timers & pass thresholds (`config.py`, `.env.example`), `TTS_VOICE_LANG=de-DE`, `STT_LANGUAGE=de` |
| **State & Grading Engines** | `mock_exam.py` (4-stage stepper skeleton), `progress.py` (streaks & retry mechanics), `content_bank.py` schema loader | `exam.py` (Goethe Sprechen `INTRO -> TEIL1..3` rules), `attempts.py` (`20`-item × `1.25`, `Teil 4 X` & `Teil 2 a–i` rules), `schreiben.py` (German greeting/closing/`du`/`Sie` regexes & `Grade-E` `<50%` zeroing), `prompts.py`, `report.py` (`filter_spoken_mistakes` German charset) |
| **Content & Voices** | Pipeline CLI mechanics (`app/tools/content.py`, `voices.py` logic) | `backend/content/a2_cards.json`, `lesen/set1..3.json`, `hoeren/set1..3.json`, `schreiben/set1..3.json`, `voices/*.onnx`, `voices.json` |
| **Frontend UI** | `Login.tsx`, `Consent.tsx` structure, `MockExamRunner.tsx` stepper, `Dashboard.tsx`, `History.tsx`, `ws.ts`, `audio.ts`, `MotionPrimitives.tsx`, `AnimatedExamStage.tsx` | `App.tsx` title, `Lobby.tsx` skill descriptions, `Cards.tsx` German hints, `ExamRoom.tsx` `de-DE` `SpeechRecognition`/`speechSynthesis`, `LesenPlayer.tsx`/`HoerenPlayer.tsx`/`SchreibenPlayer.tsx` Goethe Teil labels |
