# SprechPath — Project Documentation (Draft 1)

**Version:** M0–M8 Complete  
**Date:** 2026-12-07  
**Repository:** `c:\LOCAL-WORK\SprechPath` (target remote: `https://github.com/lakshmana24/SprechPath`)

> **Disclaimer:** SprechPath provides **practice estimates only, not official exam results**, and is not affiliated with or endorsed by the Goethe-Institut or telc. Intended for **adults (18+) only**.

---

## 1. What Was Developed

SprechPath is a lightweight, self-hostable web application for practicing the paired **Goethe-Zertifikat A2** German speaking exam. A learner signs in with an invite code, accepts the privacy notice, and completes a four-part simulated exam (`INTRO → TEIL1 → TEIL2 → TEIL3`) by voice (with live browser preview and typed fallback) against an AI **Examiner** (formal `"Sie"`, 1 short sentence) and AI **Partner** (friendly A2 fellow candidate `"Lukas"`, 1–2 short sentences). At the end, SprechPath generates and persists a structured feedback report in SQLite without ever storing raw audio.

### Core Capabilities Implemented (Milestones M0–M8)
- **M0 — Skeleton:** FastAPI backend, centralized `pydantic-settings` config (`.env`), CORS, structured JSON logging, Vite `/api` + `/ws` proxy, and pinned lockfiles.
- **M1 — Auth & Session Cap:** Invite-code authentication (`INVITE_CODES`), `itsdangerous` signed `HttpOnly` `SameSite=Lax` session cookies, in-memory per-IP login rate limiter, and an `asyncio.Semaphore(MAX_CONCURRENT_SESSIONS)` seat cap (`3` default) refusing extra concurrent WebSocket sessions politely.
- **M2 — Provider Layer:** `httpx`-based Groq Whisper STT (`whisper-large-v3-turbo`), Groq LLM router across `LLM_MODELS` with round-robin + 1-minute RPM/TPM headroom tracking + `429` `Retry-After` cooldown + timeout fallback + graceful German fallback reply, optional Llama Prompt Guard 2 safety check, browser TTS provider, `LocalSTTProvider` / `PiperTTSProvider` stubs, and `python -m app.tools.check_providers`.
- **M3 — Content Bank & Exam State Machine:** Original `backend/content/a2_cards.json` (12 Teil 1 keyword sets, 10 Teil 2 topics, 6 Teil 3 collaborative schedule scenarios), A2 role/safety prompt templates (`prompts.py`), deterministic async `ExamSession` state machine (`LOBBY → INTRO → TEIL1 → TEIL2 → TEIL3 → FINISHED → REPORT`), per-part `TalkShareTracker`, and A2 brevity post-checking (1 retry + clean trim).
- **M4 — Text-Only Exam Over WebSocket:** Full `/ws/exam` JSON protocol (`start`, `user_text`, `interim`, `repeat`, `skip_card`, `end`), config-driven payload bounds, typed WS client (`ws.ts`), and `Consent → Lobby → ExamRoom` (`Cards`, `Transcript`).
- **M5 — Voice In:** Silero VAD via `@ricky0123/vad-web` (`silero_vad_v5.onnx` + `onnxruntime-web` served locally under `/vad/`), 16 kHz mono 16-bit PCM WAV encoding (`encodeWav`), Web Speech API (`de-DE`) grey interim preview, binary WAV transcription via Groq Whisper, and automatic mic-muting while the bot thinks/speaks.
- **M6 — Voice Out & Full Loop:** Browser `speechSynthesis` (`BotSpeaker`) with `de-DE` voice selection, distinct Examiner/Partner rate & pitch, audio-out mute toggle, Whisper `STT_PROMPT` + `STT_TEMPERATURE=0.0`, tuned VAD thresholds (`redemptionMs: 3000` for 3-second learner thinking pauses), and structured backend + client turn latency logging.
- **M7 — Report & History:** SQLAlchemy 2 + Alembic SQLite persistence (`sessions`, `turns`, `reports` — zero audio columns), strict Pydantic report generation (`task_fulfilment`, `language`, `pronunciation = null / "Not assessed in this version"`, up to 3 spoken mistakes, 5 phrases, talk-share flags) with 1 JSON retry + safe fallback, user-scoped `GET /api/sessions` & `GET /api/sessions/{id}/report`, and refresh-safe `Report` + `History` views (`#report=<id>`, `#history`).
- **M8 — Hardening:** Forced transcript redaction in `INFO` logs when `APP_ENV=prod`, TTS stub/outage protection, WS disconnect recovery (**Reconnect & start new exam**), STT-outage typed fallback activation, mic retry button, `1.5 MB` client WAV guard, and a 10-minute manual verification script in `README.md`.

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

## 6. Test Case Scenarios (All Passing)

### Backend `pytest` Suite (39/39 Passing)
- `tests/test_health.py` (2):
  1. `test_health_returns_backend_ok` — `GET /api/health` returns `backend OK`.
  2. `test_settings_parses_csv_lists` — CSV env vars (`INVITE_CODES`, `LLM_MODELS`, `CORS_ORIGINS`) parse cleanly.
- `tests/test_auth.py` (6):
  3. `test_login_valid_invite_sets_cookie_and_allows_me` — Valid invite sets `HttpOnly`, `SameSite=lax` cookie and unlocks `/api/me`.
  4. `test_login_rejects_wrong_invite_code` — Wrong invite returns `401` with no cookie.
  5. `test_login_rejects_blank_display_name` — Blank display name returns `422`.
  6. `test_me_rejects_tampered_cookie` — Tampered cookie returns `401`.
  7. `test_logout_clears_session` — `/api/logout` clears session cookie.
  8. `test_login_rate_limit_blocks_excess_attempts` — Per-IP rate limiter returns `429` + `Retry-After`.
- `tests/test_limits.py` (5):
  9. `test_session_limiter_enforces_cap_and_releases` — Semaphore enforces cap and frees slots on release.
  10. `test_session_limiter_hold_releases_on_exception` — Context manager releases seat on raised error.
  11. `test_session_limiter_hold_raises_friendly_error_when_full` — Raises `SessionLimitError` with seat-full text.
  12. `test_websocket_requires_authentication` — Unauthenticated WS receives `unauthorized` and closes.
  13. `test_websocket_refuses_fourth_concurrent_session` — 4th concurrent `/ws/exam` refused with `session_cap_reached`; new seat allowed after others close.
- `tests/test_providers.py` (7):
  14. `test_llm_router_round_robin_and_headroom` — Cycles round-robin when even and routes away from heavily loaded model.
  15. `test_llm_router_429_respects_retry_after_and_falls_back` — `429` `Retry-After` sets cooldown, skips to next model, recovers after cooldown expires.
  16. `test_llm_router_timeout_falls_back_and_exhausted_returns_safe_reply` — Timeout fallback, `<think>` stripping, and safe German fallback when all fail.
  17. `test_groq_stt_transcribes_and_handles_errors` — Multipart WAV upload with `temperature` + `prompt`, plus `429` `ProviderError`.
  18. `test_prompt_guard_respects_flag_and_parses_labels` — Skips HTTP when disabled; parses `BENIGN` vs `JAILBREAK`.
  19. `test_stubs_and_factories` — Factory routing, `BrowserTTSProvider`, and `NotImplementedError` on `LocalSTTProvider` / `PiperTTSProvider`.
  20. `test_build_test_wav_produces_16khz_mono_pcm` — CLI WAV helper produces valid 16 kHz mono 16-bit PCM.
- `tests/test_cards.py` (4):
  21. `test_a2_cards_json_loads_and_meets_minimum_counts` — Validates `>= 12` Teil 1 sets, `>= 10` Teil 2 topics, `>= 6` Teil 3 scenarios, and overlapping free slots.
  22. `test_pick_session_cards_selects_complete_session` — Deterministic seeded selection.
  23. `test_teil3_rejects_schedules_with_no_overlap` — Schema rejects non-overlapping schedules.
  24. `test_card_bank_rejects_insufficient_sets` — Schema rejects under-populated card bank.
- `tests/test_exam.py` (4):
  25. `test_full_scripted_exam_transitions_through_all_parts` — Full 16-turn exam (`LOBBY → INTRO → TEIL1 → TEIL2 → TEIL3 → FINISHED → REPORT`), ensuring partner cards/schedules stay hidden.
  26. `test_low_talk_share_triggers_prompt_nudge_and_summary_flag` — Low talk share injects `LOW_TALK_SHARE_NUDGE` and flags summary.
  27. `test_language_post_check_retries_once_and_trims_if_still_long` — Over-long reply retries once and trims cleanly if still over limit.
  28. `test_skip_card_end_and_repeat_last` — `skip_card`, `end`, and zero-LLM-cost `repeat_last`.
- `tests/test_report_and_db.py` (5):
  29. `test_alembic_upgrade_creates_schema_with_no_audio_columns` — Runs `0001_initial` migration and verifies zero audio/wav columns.
  30. `test_generate_report_retries_once_on_invalid_json` — Retries once on malformed JSON, strips markdown fences, sets `pronunciation.score = None` and low-talk-share note.
  31. `test_generate_report_falls_back_gracefully_after_two_bad_json_replies` — Returns safe fallback report after two invalid JSON responses.
  32. `test_sessions_and_report_rest_endpoints_are_user_scoped` — Auth & `display_name` isolation on `/api/sessions` and `/api/sessions/{id}/report`.
  33. `test_filter_spoken_mistakes_drops_stt_punctuation_and_spacing_artifacts` — Drops comma/spacing-only entries while preserving grammar corrections.
- `tests/test_ws_exam.py` (4):
  34. `test_ws_full_text_exam_end_to_end` — Full 16-turn WS exam + persisted report + REST history verification.
  35. `test_ws_rejects_malformed_oversized_and_unsafe_frames_politely` — Malformed JSON, unknown type, oversized text, short/invalid audio, safety block, and `skip_card`/`end`.
  36. `test_ws_audio_wav_transcribes_and_advances` — Binary WAV frames drive `STTProvider`, ignore empty transcript, and advance state.
  37. `test_ws_logs_turn_latency_and_accepts_client_metrics` — Verifies `Turn latency` and `Client turn latency` `INFO` log lines.
- `tests/test_hardening.py` (2):
  38. `test_prod_logging_suppresses_transcript_text_at_info` — `APP_ENV=prod` omits user transcript text and API keys from logs.
  39. `test_oversized_audio_and_provider_outages_keep_exam_alive` — STT outage, LLM `503` outage, oversized WAV, and `PiperTTSProvider` stub keep `/ws/exam` alive through fallback report.

### Frontend Checks (All Passing)
- `vitest run` (`src/lib/audio.test.ts`, 2 tests):
  1. `writes a valid 16 kHz mono 16-bit PCM RIFF/WAVE header`
  2. `clamps out-of-range samples to 16-bit signed PCM bounds`
- `tsc -b --noEmit` (exit 0)
- `eslint .` (exit 0)
- `tsc -b && vite build` (exit 0, copies 30 `/vad/` assets)

---

## 7. Pending `VERIFY:` Checklist
- `VERIFY:` Fresh install and test run on **Python 3.12** on the personal laptop.
- `VERIFY:` **10-minute manual test script** in `README.md` on the personal laptop, including `3000 ms` VAD breathing pause and updated spoken-mistake report filter.
- `VERIFY:` `COOKIE_SECURE=true` behind HTTPS if exposed over a TLS reverse proxy.
- `VERIFY:` Live `meta-llama/llama-prompt-guard-2-86m` output if `SAFETY_CHECK_ENABLED=true` is enabled later.
