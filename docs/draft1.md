# SprechPath — Project Documentation (Draft 1)

**Version:** M0–M19 Complete (Phase 1 + Phase 2 + Phase 3)  
**Date:** 2026-12-23  
**Repository:** `c:\LOCAL-WORK\SprechPath` (target remote: `https://github.com/lakshmana24/SprechPath`)

> **Disclaimer:** SprechPath provides **practice estimates only, not official exam results**, and is not affiliated with or endorsed by the Goethe-Institut or telc. Intended for **adults (18+) only**.

---

## 1. What Was Developed

SprechPath is a lightweight, self-hostable web application for practicing the paired **Goethe-Zertifikat A2** German speaking exam. A learner signs in with an invite code, accepts the privacy notice, and completes a four-part simulated exam (`INTRO → TEIL1 → TEIL2 → TEIL3`) by voice (with live browser preview and typed fallback) against an AI **Examiner** (formal `"Sie"`, 1 short sentence) and AI **Partner** (friendly A2 fellow candidate `"Lukas"`, 1–2 short sentences). At the end, SprechPath generates and persists a structured feedback report in SQLite without ever storing raw audio.

### Core Capabilities Implemented (Milestones M0–M16)
- **M0 — Skeleton:** FastAPI backend, centralized `pydantic-settings` config (`.env`), CORS, structured JSON logging, Vite `/api` + `/ws` proxy, and pinned lockfiles.
- **M1 — Auth & Session Cap:** Invite-code authentication (`INVITE_CODES`), `itsdangerous` signed `HttpOnly` `SameSite=Lax` session cookies, in-memory per-IP login rate limiter, and an `asyncio.Semaphore(MAX_CONCURRENT_SESSIONS)` seat cap (`3` default) refusing extra concurrent WebSocket sessions politely.
- **M2 — Provider Layer:** `httpx`-based Groq Whisper STT (`whisper-large-v3-turbo`), Groq LLM router across `LLM_MODELS` with round-robin + 1-minute RPM/TPM headroom tracking + `429` `Retry-After` cooldown + timeout fallback + graceful German fallback reply, optional Llama Prompt Guard 2 safety check, browser TTS provider, `LocalSTTProvider` / `PiperTTSProvider` stubs, and `python -m app.tools.check_providers`.
- **M3 — Content Bank & Exam State Machine:** Original `backend/content/a2_cards.json` (12 Teil 1 keyword sets, 10 Teil 2 topics, 6 Teil 3 collaborative schedule scenarios), A2 role/safety prompt templates (`prompts.py`), deterministic async `ExamSession` state machine (`LOBBY → INTRO → TEIL1 → TEIL2 → TEIL3 → FINISHED → REPORT`), per-part `TalkShareTracker`, and A2 brevity post-checking (1 retry + clean trim).
- **M4 — Text-Only Exam Over WebSocket:** Full `/ws/exam` JSON protocol (`start`, `user_text`, `interim`, `repeat`, `skip_card`, `end`), config-driven payload bounds, typed WS client (`ws.ts`), and `Consent → Lobby → ExamRoom` (`Cards`, `Transcript`).
- **M5 — Voice In:** Silero VAD via `@ricky0123/vad-web` (`silero_vad_v5.onnx` + `onnxruntime-web` served locally under `/vad/`), 16 kHz mono 16-bit PCM WAV encoding (`encodeWav`), Web Speech API (`de-DE`) grey interim preview, binary WAV transcription via Groq Whisper, and automatic mic-muting while the bot thinks/speaks.
- **M6 — Voice Out & Full Loop:** Browser `speechSynthesis` (`BotSpeaker`) with `de-DE` voice selection, distinct Examiner/Partner rate & pitch, audio-out mute toggle, Whisper `STT_PROMPT` + `STT_TEMPERATURE=0.0`, tuned VAD thresholds (`redemptionMs: 3000` for 3-second learner thinking pauses), and structured backend + client turn latency logging.
- **M7 — Report & History:** SQLAlchemy 2 + Alembic SQLite persistence (`sessions`, `turns`, `reports` — zero audio columns), strict Pydantic report generation (`task_fulfilment`, `language`, `pronunciation = null / "Not assessed in this version"`, up to 3 spoken mistakes, 5 phrases, talk-share flags) with 1 JSON retry + safe fallback, user-scoped `GET /api/sessions` & `GET /api/sessions/{id}/report`, and refresh-safe `Report` + `History` views (`#report=<id>`, `#history`).
- **M8 — Hardening:** Forced transcript redaction in `INFO` logs when `APP_ENV=prod`, TTS stub/outage protection, WS disconnect recovery (**Reconnect & start new exam**), STT-outage typed fallback activation, mic retry button, `1.5 MB` client WAV guard, and a 10-minute manual verification script in `README.md`.
- **M9 — Content Pipeline & Review CLI:** Strict Pydantic content schemas (`content_bank.py`), offline generation + blind solver verification + A2 readability/structure checks (`app.tools.content generate/export-review/approve/reject/status`), and strict `ALLOW_UNAPPROVED_CONTENT=false` approval gate.
- **M10 — Lesen Module:** 3 generated sets (20 items each), deterministic scorer (`× 1.25` to `/25`), `LesenPlayer` (30m exam timer, sticky reading passage, Teil 4 click-to-match / drag-drop / keyboard `A–F`, `X`, autosave, refresh resume via `#lesen=`), and automatic `mistakes` recording.
- **M11 — Piper Voices & Infrastructure:** Isolated `.venv-piper` (`piper-tts`) long-lived JSONL subprocess (`piper_worker.py`), content-addressed WAV cache (`audio_cache.py`) + authenticated `GET /api/audio/{hash}.wav`, `voices.json` + audition tool, seeded random Examiner/Partner pairing (never shared, persona gender matched), and Sprechen audio playback + browser fallback.
- **M12 — Hören Module:** 3 generated sets (20 items each, icon+label visual substitute for Teile 2–3 noted in `README.md`), pure-Python multi-speaker PCM WAV stitching (`hoeren_audio.py`), atomic server-side exam/mock play-count limits (`2` for Teil 1 & 4, `1` for Teil 2 & 3), 4s repeat pause, and custom SVG progress ring + waveform UI.
- **M13 — Schreiben Module:** 3 generated sets (SMS `du` 20–30w + Email `Sie` 30–40w), deterministic checks (word count, `<50%` Grade-E floor, greeting/closing, `du`/`Sie` register), prompt-injection-hardened LLM 4-criterion rubric + bilingual DE/EN corrections, and interactive `SchreibenPlayer`.
- **M14 — UI & Animation Pass:** Home hub with 4 skill cards + strip, CSS-first light/dark theme variables, 3D card flip, `BotAvatar`, `MicWaveform` (`AnalyserNode`), timer warnings, `AnimatedCounter`, mobile `>= 44 px` touch targets, and full `prefers-reduced-motion` support.
- **M15 — Full Mock Exam, Progress & Mistake Bank:** End-to-end 4-module mock simulation (`Lesen → Break → Hören → Break → Schreiben → Break → Sprechen → 100-pt Results`), zero mid-mock feedback, `#mock=<id>` F5 resume, configurable Sprechen `/25` mapping (`SPRECHEN_SCORE_FORMULA`), `#dashboard` timelines, gentle streak stats, and interactive Mistake Bank retry (`GET/POST /api/mistakes/retry`).
- **M16 — Playwright E2E, Axe & Hardening:** `FAKE_PROVIDERS=true` deterministic test mode (guarded off in `prod`), Playwright + `@axe-core/playwright` E2E suite (`frontend/e2e/exam.spec.ts`), content lint + key-leak verification (`test_content_lint_and_hardening.py`), and README test documentation.
- **M17 — Full `20/20` Real Content Sets & Voice Genders:** Fixed all 10 `needs_fix` items across `lesen`, `hoeren`, and `schreiben`, replaced placeholder icon names with Unicode emojis, approved all 9 sets (`20/20`, `20/20`, `2/2`), and calibrated `voices.json` genders (`kerstin` female, `ramona` female, `thorsten` male).
- **M18 — Full-Suite Rebrand, Color Themes & Card Flips:** Rebranded global header and navigation copy to **`Goethe-Zertifikat A2 Practice Suite`**, added distinct color-coded skill themes across light/dark modes, 3D card flips across Sprechen Teile 1–3, and interactive Mistake Bank flashcards on `#dashboard`.
- **M19 — Full-Mock Animated Voice-Matched Characters:** Added `AnimatedExamStage.tsx` showing illustrated male/female Examiner & Partner speakers matched to `voiceInfo` genders and synced to active playback exclusively during **Full A2 Mock Exam** runs.

---

## 2. Tech Stack

### Backend (Python)
- **Runtime developed/tested on:** Python `3.14.7` (target spec: Python `3.12+`)
- **Web & Async:** `fastapi==0.165.2`, `starlette==1.10.0`, `uvicorn==0.55.0`, `websockets==17.4`, `anyio==4.16.0`
- **Config & Validation:** `pydantic==2.14.4`, `pydantic-settings==2.16.4`, `python-dotenv==1.2.4`
- **HTTP & Auth:** `httpx==0.29.0`, `itsdangerous==2.2.0`
- **Database & Migrations:** `SQLAlchemy==2.1.10`, `alembic==1.20.1`, SQLite (`sprechpath.db`)
- **Testing:** `pytest==9.2.0`, `pytest-asyncio==1.5.0`

### Frontend (TypeScript / React)
- **Runtime developed/tested on:** Node.js `v24.20.0`, npm `11.19.0`
- **UI & Build:** `react@^19.1.0`, `react-dom@^19.1.0`, `vite@^6.3.5`, `typescript@~5.8.3`, `tailwindcss@^4.1.4`, `@tailwindcss/vite@^4.1.4`, `vite-plugin-static-copy@^2.3.1`
- **Audio & Speech:** `@ricky0123/vad-web@^0.0.31` (bundles `onnxruntime-web` + Silero VAD `.onnx`), Browser `MediaDevices` / `AudioContext`, Web Speech API (`SpeechRecognition`), Web Speech Synthesis (`speechSynthesis`)
- **Lint & Tests:** `eslint@^9.25.1`, `typescript-eslint@^8.31.0`, `vitest@^3.1.4`

### External Free-Tier AI Services (Groq API)
- **STT:** `whisper-large-v3-turbo` (`POST /openai/v1/audio/transcriptions`)
- **LLM Router Pool:** `openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `qwen/qwen3.8-27b` (`POST /openai/v1/chat/completions`)
- **Optional Safety Classifier (off by default):** `meta-llama/llama-prompt-guard-2-86m`

---

## 3. Module Inventory

### Backend (`backend/`)
| Module / File | Purpose |
| --- | --- |
| `app/config.py` | Single `pydantic-settings` configuration loader reading `.env` (keys, model lists, limits, timeouts, paths). |
| `app/main.py` | FastAPI app factory (`create_app`), structured JSON logger, `/api/health`, `/api/login`, `/api/logout`, `/api/me`, `/api/sessions`, `/api/sessions/{id}/report`, and `/ws/exam` WebSocket pipeline. |
| `app/auth.py` | Constant-time invite verification, `URLSafeTimedSerializer` session cookies, HTTP/WS auth extractors, and in-memory per-IP `LoginRateLimiter`. |
| `app/limits.py` | `SessionLimiter` wrapping `asyncio.Semaphore(MAX_CONCURRENT_SESSIONS)` with immediate non-blocking refusal and guaranteed release. |
| `app/db.py` | SQLAlchemy 2 engine/session factory and ORM tables (`sessions`, `turns`, `reports` — no audio columns) + query/write helpers. |
| `alembic/` & `alembic.ini` | Alembic environment and `0001_initial` schema migration. |
| `app/exam.py` | Card bank Pydantic schema & loader, `TalkShareTracker`, A2 brevity post-check + trimmer, and deterministic `ExamSession` async state machine. |
| `app/prompts.py` | Plain-string system/turn/report templates enforcing A2 register, injection defense, and spoken-transcript evaluation rules. |
| `app/report.py` | Strict `LLMReportPayload` / `ExamReport` Pydantic schemas, 1-retry JSON validation, `filter_spoken_mistakes`, and safe fallback report builder. |
| `app/providers/base.py` | `STTProvider`, `LLMProvider`, `TTSProvider`, `SafetyProvider` protocols, DTOs, and `ProviderError`. |
| `app/providers/groq_llm.py` | `GroqLLMRouter` (round-robin + 1-min RPM/TPM headroom + `429` `Retry-After` cooldown + `<think>` stripping + fallback) and `GroqPromptGuard`. |
| `app/providers/groq_stt.py` | `GroqSTTProvider` posting 16 kHz WAV + `temperature` + `prompt` to Groq Whisper. |
| `app/providers/tts_browser.py` | `BrowserTTSProvider` returning `speak_in_browser=True` (no server audio). |
| `app/providers/stt_local.py`, `tts_piper.py` | Phase-2 `NotImplementedError` stubs for `faster-whisper` and Piper TTS. |
| `app/tools/check_providers.py` | CLI smoke test sending a German prompt to each configured LLM and a generated 16 kHz WAV to Groq STT. |
| `content/a2_cards.json` | Original Goethe-A2 content bank (12 Teil 1 sets, 10 Teil 2 topics, 6 Teil 3 schedules). |

### Frontend (`frontend/src/`)
| Module / File | Purpose |
| --- | --- |
| `App.tsx` | Top-level router (`Login → Consent → Lobby → ExamRoom → Report → History`), health indicator, and hash-based report reload (`#report=<id>`). |
| `lib/ws.ts` | Typed `ExamSocket` WebSocket client (`/ws/exam`) with React `<StrictMode>`-safe close handling, binary audio send, and client latency metrics. |
| `lib/audio.ts` | Pure `encodeWav` (16 kHz mono 16-bit PCM), mic error classifier, and Silero `VoiceCapture` (`MicVAD`, `3000 ms` pause window). |
| `lib/speech.ts` | `LiveSpeechRecognizer` (`SpeechRecognition`, `de-DE` interim preview) and `BotSpeaker` (`speechSynthesis` queue with Examiner/Partner voice/rate/pitch + watchdog). |
| `components/Login.tsx` | Invite code + display name sign-in form with inline error display. |
| `components/Consent.tsx` | 18+ age confirmation and browser speech / Groq privacy notice. |
| `components/Lobby.tsx` | Exam structure overview, practice-estimate disclaimer, and entry to ExamRoom / History. |
| `components/ExamRoom.tsx` | Exam banner, timer, VAD/mic status badge, `Cards` + `Transcript`, repeat/skip/end/mute controls, text fallback, and WS/mic recovery. |
| `components/Cards.tsx` | Renders Intro checklist, Teil 1 active card, Teil 2 prompt/keywords, Teil 3 user schedule table, and talk-share summary. |
| `components/Transcript.tsx` | Scrollable live transcript panel showing Examiner, Partner, finalized user turns, and grey interim preview. |
| `components/Report.tsx` | Renders practice-estimate banner, 3 rubric cards, low-talk-share warning, top mistakes, 5 phrases, talk-share breakdown, and saved transcript. |
| `components/History.tsx` | Lists user's persisted sessions from `/api/sessions` and opens saved reports via `/api/sessions/{id}/report`. |

---

## 4. Challenges Encountered & Solutions

1. **PowerShell `npm` script execution policy & Python 3.14 environment:**
   - *Challenge:* Running `npm` directly in Windows PowerShell failed because `npm.ps1` is blocked by execution policy, and only Python `3.14.7` was installed locally (vs. `3.12` target).
   - *Solution:* Used `npm.cmd` in PowerShell scripts/docs and pinned current Python 3.14-compatible stable wheels (`fastapi==0.165.2`, `SQLAlchemy==2.1.10`, `pydantic-core==2.50.5`), marking Python 3.12 re-verification with `VERIFY:`.

2. **Non-blocking semaphore refusal (`M1`):**
   - *Challenge:* `asyncio.Semaphore.acquire()` waits indefinitely when full instead of refusing a 4th concurrent user.
   - *Solution:* Wrapped `asyncio.Semaphore` in `SessionLimiter.try_acquire()` checking `self._semaphore.locked()` right before `acquire()` (no `await` in between) to reject immediately with `"all exam seats are taken, try again in a few minutes"`.

3. **Stuck `"Connecting..."` + `"WebSocket connection error."` in `ExamRoom` (`M4`):**
   - *Challenge:* Two issues occurred together during manual testing: (a) an orphaned M1 `uvicorn` process (PID `1040`) was still holding port `8000` and ignoring `{"type":"start"}`, and (b) React 19 `<StrictMode>` unmounted `ExamRoom` immediately while WebSocket #1 was `CONNECTING`, causing `ws.close()` to abort the handshake and trigger `onerror`.
   - *Solution:* Restarted the backend cleanly and updated `ExamSocket.close()` in `ws.ts` to detach handlers, track a `disposed` flag, and defer closing a `CONNECTING` socket until `onopen` fires.

4. **Serving Silero VAD & ONNX WASM assets locally without CDNs (`M5`):**
   - *Challenge:* `@ricky0123/vad-web` requires `.onnx`, worklet JS, and `onnxruntime-web` `.wasm`/`.mjs` files at runtime.
   - *Solution:* Configured `vite-plugin-static-copy` in `vite.config.ts` to serve and bundle 30 runtime assets under `/vad/`, keeping `localhost` and self-hosted deployments self-contained without committing binaries to Git.

5. **Voice-in transcription accuracy & premature 1-second cutoffs (`M5`–`M6`):**
   - *Challenge:* Initial Whisper transcripts missed/altered German words, Chrome's `SpeechRecognition` dropped earlier utterance words when reading from `event.resultIndex`, and a `1100 ms` VAD `redemptionMs` cut off recordings during brief 1-second learner breathing pauses.
   - *Solution:* Added configurable `STT_PROMPT` and `STT_TEMPERATURE=0.0` in `groq_stt.py`, accumulated `SpeechRecognition` results from index `0`, tuned VAD thresholds (`preSpeechPadMs: 320`, `minSpeechMs: 250`, `positiveSpeechThreshold: 0.45`, `negativeSpeechThreshold: 0.30`), and raised `redemptionMs` to `3000 ms` (3-second pause, configurable via `VITE_VAD_REDEMPTION_MS`).

6. **Alembic `fileConfig` disabling app loggers (`M7`):**
   - *Challenge:* Running `alembic.command.upgrade` in tests invoked `logging.config.fileConfig` with default `disable_existing_loggers=True`, silencing `sprechpath.app` `INFO` logs in subsequent tests.
   - *Solution:* Updated `backend/alembic/env.py` to pass `disable_existing_loggers=False` and added `path_separator = os` in `alembic.ini`.

7. **Report LLM flagging STT punctuation & spacing artifacts (`M7`–`M8`):**
   - *Challenge:* Real voice tests produced feedback items like `"Guten Tag Frau Weber." → "Guten Tag, Frau Weber."` (missing comma) and `"Gutentag" → "Guten Tag"` (Whisper spacing).
   - *Solution:* Updated `prompts.py` to forbid punctuation/spelling/word-spacing flags on STT transcripts and added deterministic `filter_spoken_mistakes()` in `report.py` to drop any item where normalized spoken characters (`_normalize_spoken`) are identical.

---

## 5. Observed Logs & Live Run Outputs

### A. Live Provider Smoke Check (`python -m app.tools.check_providers`)
```text
Checking 3 LLM model(s)...
  [OK] openai/gpt-oss-120b | 692 ms | 164 tokens | Hallo Anna, schön dich kennenzulernen!
  [OK] openai/gpt-oss-20b | 504 ms | 172 tokens | Hallo Anna, schön dich kennenzulernen!
  [OK] qwen/qwen3.8-27b | 869 ms | 41 tokens | Hallo Anna, schön, dich kennenzulernen!

Checking STT model (whisper-large-v3-turbo)...
  [OK] whisper-large-v3-turbo | 270 ms | ...
```

### B. Live M1 Auth & 4th Concurrent WebSocket Refusal
```text
4TH_WS: {"type":"error","code":"session_cap_reached","message":"all exam seats are taken, try again in a few minutes"}
LIVE_M1_OK
```

### C. M3 Scripted State Machine Transition Check
```text
INTRO
turn=1 -> TEIL1
...
turn=8 -> TEIL1
turn=9 -> TEIL2
turn=10 -> TEIL2
turn=11 -> TEIL2
turn=12 -> TEIL3
...
turn=15 -> TEIL3
turn=16 -> FINISHED
report_state -> REPORT
```

### D. Live M4 Browser Exam Completion (10:58 Session)
- **INTRO:** `50%` (2 user / 2 bot words)
- **TEIL1:** `54%` (96 user / 82 bot words)
- **TEIL2:** `83%` (151 user / 32 bot words)
- **TEIL3:** `61%` (119 user / 77 bot words)

### E. Structured Latency Log Format Verified in `test_ws_logs_turn_latency_and_accepts_client_metrics`
```json
{"ts": "...", "level": "INFO", "logger": "sprechpath.app", "msg": "Turn latency (part=INTRO, stt_ms=0, llm_ms=0, total_ms=1)"}
{"ts": "...", "level": "INFO", "logger": "sprechpath.app", "msg": "Client turn latency (part=TEIL1, event=bot_reply_start, latency_ms=412)"}
```

---

## 6. Test Case Scenarios (M0–M16 Passing Summary)

- **Backend `pytest` Suite (`backend/tests/`, 70/70 passed):**
  - `test_health.py` (2), `test_auth.py` (6), `test_limits.py` (5), `test_providers.py` (7), `test_cards.py` (4), `test_exam.py` (5), `test_report_and_db.py` (6), `test_ws_exam.py` (4), `test_hardening.py` (2)
  - **Phase 2 Additions (29 tests):**
    - `test_content_pipeline.py` (5) — schemas, A2 sentence/grammar limits, blind solver mismatch flagging, `approved`-only API gating, script stripping.
    - `test_lesen.py` (3) — migration `0002`, Teil 4 `X`/unanswered/double-used-ad edge cases, Practice/Exam lifecycle & Mistake Bank capture.
    - `test_voices_and_piper.py` (4) — migration `0003`, seeded voice pairing (never shared), WAV cache LRU eviction & fake worker crash restart, `/api/audio` path-traversal/auth checks.
    - `test_hoeren.py` (5) — migration `0004`, gender-matched speaker assignment, PCM resampling/stitching, Teil 2 double-used option scoring, exam play-count enforcement (`1` vs `2` plays) vs unlimited practice.
    - `test_schreiben.py` (4) — migration `0005`, deterministic word-range/`<50%` Grade-E/register checks, prompt-injection defense + JSON retry + fallback, strong vs weak API scoring.
    - `test_mock_and_progress.py` (4) — migration `0006`, `default` vs `conservative` Sprechen `/25` formulas, written/oral pass minimums, full 4-module mock + F5 resume + dashboard + mistake retry.
    - `test_content_lint_and_hardening.py` (4) — `FAKE_PROVIDERS=true` forbidden in `prod`, served approved content A2 lint, zero key/script leaks across endpoints, FakeTTS audio serving & broken Piper graceful browser fallback.
- **Frontend Unit, Type-Check, Lint & Build (`frontend/`, all exit 0):**
  - `vitest run src`: **4/4 passed** (`audio.test.ts` WAV encoder + `MotionPrimitives.test.ts` reduced motion & progress math).
  - `tsc -b --noEmit`, `eslint .`, `vite build`: **0 errors, 0 warnings**.
- **Playwright E2E & `@axe-core/playwright` (`frontend/e2e/exam.spec.ts`, 7/7 passed):**
  1. Login invite rejection, 18+ consent, Lobby, and Axe accessibility scans.
  2. Lesen Exam mode (countdown, Teil 4 click + keyboard `b`/`x` matching, Axe scan, hidden keys on submit).
  3. Hören Exam mode (Teil 2 1-play WAV clip playback, server count enforcement to `0` plays left, Axe scan).
  4. Schreiben Practice mode (live `24 / 20–30 words` counter, AI rubric & bilingual DE/EN corrections, Axe scan).
  5. Sprechen text + fake voice exam + concurrent `MAX_CONCURRENT_SESSIONS=3` refusal on 4th session (`Exam seat refused`), Axe scan.
  6. Full 4-module Mock exam with F5 refresh-and-resume inside Lesen & Break screens, Sprechen WS turn, 100-pt Results (Practice Estimate & unassessed Pronunciation), Dashboard `#dashboard`, and Mistake Bank retry.
  7. Mobile viewport (`375×812`) zero horizontal overflow + `prefers-reduced-motion: reduce` animation collapse.

---

## 7. Challenges Encountered (Phase 2 Highlights)

1. **Piper Python Version Isolation (`M11`):** `piper-tts` required Python `3.12` while the app environment runs on `3.14.7`; solved by running `piper_worker.py` in a separate `.venv-piper` over async JSONL stdin/stdout with auto-restart and browser TTS fallback.
2. **React 19 `<StrictMode>` Concurrent Seat Race (`M16`):** Vite dev `<StrictMode>` opened/closed two `/ws/exam` sockets milliseconds apart on mount, temporarily racing against `asyncio.Semaphore(3)` when 3 users connected concurrently; solved cleanly by debouncing the initial `ExamSocket.connect()` by `25 ms` with cleanup cancellation on unmount.
3. **ARIA `role="tablist"` Compliance (`M16`):** `@axe-core/playwright` caught `Save & exit` inside `<div role="tablist">` on `LesenPlayer.tsx`; separated the button into a sibling wrapper outside `role="tablist"`.

---

## 8. Pending `VERIFY:` Checklist
See the authoritative `VERIFY:` list in `README.md` (`Python 3.12` host verification, live personal laptop 10-minute walkthrough, approving generated sets in `exports/`, listening to `audio_cache/audition/*.wav` to finalize `voices.json` genders, and a live Chrome/Edge 4-module Mock run against Groq).
