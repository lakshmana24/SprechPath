# SprechPath: Master Prompt, Phase 2 (Lesen, Hören, Schreiben, Piper voices, UI, Full Mock, Tests)

Paste this whole file into Antigravity. Keep a copy in the repo as `docs/MASTER_PROMPT_PHASE2.md`. It continues the project after M0 to M8 (see `docs/MASTER_PROMPT.md` and the current project documentation). All earlier rules still apply.

---

## 0. How you must work (unchanged, restated)

1. **Read the existing code first.** Before planning, read `docs/`, `README.md`, `backend/app/*`, `frontend/src/*` and the tests. Build on what exists. Do not rewrite working code without telling me why.
2. **Plan first, then wait for my "go".** Before each milestone, write a short plan (files, decisions, risks). After the milestone: tests, "how to verify" commands, then stop and wait for my review. Never start the next milestone on your own.
3. **Nothing hardcoded.** Every limit, model name, path, voice, speed, count and threshold comes from `.env` through `pydantic-settings`, or from a content or voices JSON file. Add every new key to `.env.example`.
4. **Flat and minimal.** No new framework unless I approve it. Add files only when needed.
5. **Production-quality code.** Type hints, docstrings, structured logging, clear errors, tests.
6. **Be honest.** Mark anything you could not verify with `VERIFY:` in the README. If an official detail below turns out wrong, tell me and follow the source.
7. **Git:** commit at the end of each milestone with a clear message. **Do not push** and do not touch remotes. Never commit `.env`, `*.db`, `voices/`, `audio_cache/`.
8. **Scope guard:** level **A2 only** for all content. No deployment, no Docker, no Tailscale, no Cloudflare, no tunnels, no ffmpeg, no paid or card-required services. Deployment happens only after the whole of Phase 2 is finished and I ask for it.

## 1. What we are building in this phase

Add the three written and listening modules in the **Goethe-Zertifikat A2 format**, give the bots **real German voices through Piper** with random voice variation per exam, make the UI **more interactive and animated**, combine everything into a **full mock exam** with a score out of 100, and add **end-to-end tests**. Speaking (Sprechen) already exists and must keep working.

### Official A2 format (from Goethe's published rules and model exam; match the structure, write all content originally)

| Module | Time | Structure |
|---|---|---|
| **Lesen** | 30 min, 20 items | Teil 1: newspaper-style text, 5 items, multiple choice a/b/c. Teil 2: information board or notice, 5 items, multiple choice a/b/c (the options can include "other/none"). Teil 3: private email, 5 items, multiple choice a/b/c. Teil 4: 5 people with needs matched to 6 ads a to f, plus "X = no matching ad"; each ad is used at most once. |
| **Hören** | about 30 min, 20 items | Teil 1: five short announcements or messages, each played **twice**, a/b/c. Teil 2: one longer conversation, played **once**, 5 items matched to 9 options a to i, each used once. Teil 3: five short conversations, each played **once**, a/b/c. Teil 4: one radio interview, played **twice**, 5 statements right or wrong. |
| **Schreiben** | 30 min | Teil 1: informal SMS, **20 to 30 words**, 3 required content points. Teil 2: semi-formal email, **30 to 40 words**, 3 required content points. |
| **Sprechen** | 15 min | Already built (Intro, Teil 1, 2, 3). |

**Scoring (official):** each written module is 20 raw points scaled by **1.25** to 25. Sprechen is 25. Total 100. **Pass: at least 60 in total, at least 45 of the 75 written points, at least 15 of the 25 oral points.** Show all of this as a **practice estimate, never an official result**.

**Deviation to flag in the README:** the official Hören Teil 2 and Teil 3 use pictures. We cannot create pictures, so use **icon or emoji plus short text labels** as the answer options. Mark this clearly as a deliberate deviation.

## 2. Content rules (very important)

- **All content must be original.** Use the official materials for structure only. Do not copy or closely paraphrase any official text.
- **Level A2 constant:** short sentences (config: max 14 words per sentence on average, 20 hard max), common vocabulary, present tense, Perfekt, modal verbs, simple connectors (und, aber, weil, dass, denn, deshalb). No Konjunktiv II beyond "möchte/würde gern", no passive beyond simple cases, no idioms, no dialect.
- **Realistic A2 topics:** daily life, shopping, travel, work, school, health, free time, housing, simple events. No politics, no sensitive topics, no real people, no real brands.
- **Volume:** **3 sets per module.** One set = a complete module: Lesen 4 Teile (20 items), Hören 4 Teile (20 items), Schreiben 2 tasks.
- **Quality gate (mandatory):** content is generated offline, never live during an exam. Every item has `status: draft | machine_checked | approved`, and **only `approved` items are served** (config flag `ALLOW_UNAPPROVED_CONTENT=false`, which may be true only in dev and test). Pipeline: generate with a Groq LLM into a strict schema, then run an independent **solver pass** (a different model answers the questions blind) and compare with the answer key. Any mismatch, ambiguity or A2-limit violation marks the item `needs_fix` with the reason. I review everything myself before approval.
- **Review tooling (CLI plus Markdown, no extra web UI):** `python -m app.tools.content export-review <module> <set>` writes a readable Markdown file with the text, the questions, the key, the rationale, the solver result and the flags. `python -m app.tools.content approve <item_id>` and `reject <item_id> --reason "..."` change the status. `python -m app.tools.content status` prints counts per module, set and status.
- **No answer leaks:** the API must never send answer keys, rationales or other-ad matches to the client before submission.

## 3. Voices with Piper (cross-cutting)

I already downloaded several German Piper voices into `./voices` (`*.onnx` plus `*.onnx.json` pairs). Piper is GPL and may not install on the Python version of the app (3.14), so **do not add `piper-tts` to the app's environment.** Instead:

- **Piper runs in a separate virtual environment**, pointed to by `PIPER_PYTHON` (path to that venv's `python`). If `PIPER_PYTHON` is unset or broken, the app falls back to the existing browser TTS and says so clearly in logs and in the UI.
- Write `backend/app/piper_worker.py`: a small standalone script run by `PIPER_PYTHON` as a **long-lived worker process**. It reads JSON lines from stdin (`{"id","voice","text","length_scale"}`), loads each voice once and keeps it in memory, and writes a WAV file to the audio cache and a JSON line back (`{"id","path","duration_ms"}` or an error). The app talks to it through an async wrapper `providers/tts_piper.py` (replace the stub). It must restart the worker if it dies, apply timeouts, and never block the event loop.
- **Audio cache:** `AUDIO_CACHE_DIR`, filenames from a hash of (voice, length_scale, text). Same inputs, no re-synthesis. Config limit `AUDIO_CACHE_MAX_MB` with oldest-first cleanup. WAV only.
- **Serving audio:** `GET /api/audio/{hash}.wav`, authenticated by the session cookie, with a strict filename check (hex hash only, no path traversal). The server never returns raw file paths.
- **Voice pool:** `backend/content/voices.json` lists each voice: `id` (for example `de_DE-thorsten-medium`), `gender` (`female`, `male` or `unknown`), `enabled`, optional `length_scale` override, `display_name`. At startup, scan `VOICES_DIR`, build the pool from files that exist, and log any voice that is in the folder but not in the JSON. Provide `python -m app.tools.voices audition`, which synthesizes one standard A2 sentence per voice into `audio_cache/audition/` so I can listen and fill in the genders. Until a gender is known, treat it as `unknown` and never use that voice where gender matters.
- **Speed (slow, clear, A2-friendly):** `PIPER_LENGTH_SCALE_HOEREN=1.2`, `PIPER_LENGTH_SCALE_SPEAKING=1.1`. A higher value is slower. Use `length_scale` from the voice's JSON as the base and apply these as the override for each context. I will tune by ear. Verify the exact parameter name and its direction in the Piper version installed (`--help`) and log the Piper version at startup.
- **Random variation per exam, with rules:**
  - Each Sprechen exam picks voices at random from the enabled pool with a **per-session seed** that is stored with the session, so a report or replay can show which voices were used.
  - **The examiner and the partner must never get the same voice.** Add a test.
  - The partner's persona (name and pronouns in the prompt) follows the chosen voice's gender, from a configurable name list (for example male: Lukas, Jonas, Felix; female: Anna, Lena, Marie). If the gender is `unknown`, use a neutral first name and avoid gendered wording.
  - For Hören dialogues, each speaker in a script carries a `gender`. The two speakers of one dialogue must get **different voices**, matched by gender when possible, picked at random per mock exam. For announcements, interviews and the other single-speaker items, pick any enabled voice. Avoid using the same voice for two neighbouring items in one exam when the pool is large enough.
  - If the pool is too small for a rule, degrade gracefully (log a warning, never crash) but never let examiner and partner share a voice. If only one voice is enabled, fall back to browser TTS for the second role and say so.
- **Latency target for Sprechen:** from the end of the bot's text to the start of audio under 1.5 s on this laptop for 1 to 2 short sentences, after the worker is warm. Pre-load the two chosen voices at session start. Measure and log it. If it misses the target, keep Piper as an option and make browser TTS the config default, and tell me honestly.

## 4. Data model additions (Alembic migration per milestone)

- `attempts(id, user_display_name, module, set_id, mode[practice|exam|mock], started_at, finished_at, raw_score, scaled_score, answers_json, voice_assignment_json, status)`.
- `mock_exams(id, user_display_name, started_at, finished_at, lesen_attempt_id, hoeren_attempt_id, schreiben_attempt_id, sprechen_session_id, total_score, passed, breakdown_json)`.
- `mistakes(id, user_display_name, module, item_id, user_answer, correct_answer, rationale, created_at, reviewed_at)`.
- Still **no audio columns** and no raw user audio anywhere.

## 5. API sketch (adapt to the existing style, user-scoped, cookie auth)

- `GET /api/modules` returns the available sets per module and which are approved.
- `POST /api/attempts` (module, set or random, mode) returns the attempt id and the **question payload without keys**.
- `POST /api/attempts/{id}/answers` saves answers (autosave while in progress).
- `POST /api/attempts/{id}/submit` returns the score and, in practice mode, the feedback with rationales (in exam and mock modes, the full feedback only after the whole mock ends).
- `GET /api/attempts/{id}/audio/{item_id}` serves a Hören item and **enforces the play count on the server** in exam and mock modes (Teil 1 and 4: 2 plays, Teil 2 and 3: 1 play). Practice mode is unlimited.
- `POST /api/schreiben/{attempt_id}/evaluate` is the LLM evaluation of one written text.
- `POST /api/mock` starts a mock exam, `GET /api/mock/{id}` returns its state and result, `GET /api/progress` returns the dashboard data.

## 6. Milestones. Plan first, stop after each one.

**M9: Content pipeline and review tools**
Schemas (Pydantic) for Lesen, Hören and Schreiben items with `status`, `id`, `set_id`, `teil`, answer key, rationale. The content generator (`python -m app.tools.content generate <module> <set>`) using the Groq router, with the solver pass and the A2 limit checks (sentence length, banned structures from config). The review CLI (`export-review`, `approve`, `reject`, `status`). The loader that serves only approved items. Tests: schema validation, solver mismatch detection (mocked LLM), the approval gate, and no key leakage in the API payload. *Verify:* generate one Lesen Teil 1 draft, export it for review, approve it, and see it appear in `/api/modules`.

**M10: Lesen module**
Content for 3 sets (generated, then I review). Backend scoring (1 point per item, 20 points, scaled by 1.25). Frontend: a Lesen player with a timer (30 min in exam mode), a text pane next to the questions, tap or click to choose a/b/c, **Teil 4 matching by tap-to-select then tap-to-place, plus drag and drop on desktop, and full keyboard support**, "X = no match" handling, autosave, submit, result screen with per-item feedback and rationale (practice) or score only (exam). Failed items go to the mistake bank. Tests for scoring edge cases (Teil 4 with X, unanswered items, double-used ads). *Verify:* complete a set in practice and exam mode.

**M11: Piper infrastructure and voices**
Everything in section 3: the worker, the async wrapper, the cache, the audio endpoint, `voices.json`, the audition tool, voice pool and seeded random assignment, the fallback to browser TTS. Switch the **Sprechen** bots to Piper when available: the examiner and the partner get different random voices per session, the persona name follows the voice gender, and the WS `bot` message gains an `audio_url` field (keep `text` and `speak`). The frontend plays the audio, mutes the mic while it plays, and falls back to `speechSynthesis` when no `audio_url` is present. Tests: the examiner and the partner never share a voice, seeded reproducibility, the cache hit path, worker restart (with a fake worker), a path traversal attempt on the audio endpoint. *Verify:* run `audition`, then a full Sprechen exam with Piper voices, and report the measured latency.

**M12: Hören module**
Audio generation: `python -m app.tools.content render-audio <set>` (optional pre-warm). At runtime, items synthesize on first use, with the voice assignment stored on the attempt. Scripts have speakers with gender and optional pauses (config: pause between turns, pause before the repeat). Play-count enforcement on the server and in the UI (a clear "plays left" indicator), the repeat for Teil 1 and 4 with the official-style pause. Teil 2 and 3 options are icon plus text labels (the deviation noted above). Content for 3 sets. Scoring as in Lesen. Wrong answers go to the mistake bank. Tests for play-count enforcement, voice assignment rules and scoring. *Verify:* complete a Hören set in exam mode, and confirm that a second play of a one-play item is refused.

**M13: Schreiben module**
Content for 3 sets (2 tasks each, original situations, 3 required points each). Frontend: the prompt with its 3 points as a checklist, a live word counter against the limit (20 to 30 and 30 to 40), a text area without spellcheck assistance in exam mode, a timer. Evaluation: **deterministic checks first** (word count within range or flagged, greeting and closing present, register: du versus Sie), then **one LLM call** with a strict JSON schema that returns: for each of the 3 points covered yes or no with a quote; the four criteria of Goethe's A2 writing assessment (task fulfilment, coherence, vocabulary, structures; `VERIFY:` the exact criteria names and the point split between Teil 1 and Teil 2 in Goethe's examiner sheets for the model exam, and implement exactly what you find; if you cannot confirm it, use an equal split of the 20 points, and flag it in the README); up to 3 corrections with an explanation in simple German and English. Validate with Pydantic, retry once, fall back safely. Prompt-injection defence: treat the learner's text as data. Tests with mocked LLM. *Verify:* submit a good and a weak text and compare the results.

**M14: UI and animation pass**
Goal: a calm, polished, more interactive feel, still lightweight and accessible.
- A home screen with the four skills as cards (Lesen, Hören, Schreiben, Sprechen), a mock exam card, progress and the mistake bank.
- Smooth page and part transitions, a card flip for Sprechen keyword cards, a progress bar that fills as you answer, a timer that changes colour and pulses in the last minutes, answer selection feedback, a score count-up on results, and subtle success states.
- A live **mic waveform** (Web Audio `AnalyserNode`) and an animated **bot avatar** with listening, thinking and speaking states in the Sprechen room.
- Hören player with a custom play button, a progress ring, "plays left" dots and a waveform bar.
- **CSS-first.** Add a small animation library only if you justify it in the plan (size, need). No heavy libraries, no autoplay sounds.
- **Must respect `prefers-reduced-motion`** (disable or simplify all animation), keep contrast, visible focus, and keyboard operation for every control. Mobile first, no horizontal scrolling, touch targets at least 44 px.
- Light and dark themes through CSS variables, respecting the system setting.
*Verify:* a short visual check list in the README, with a reduced-motion test.

**M15: Full mock exam, progress dashboard and mistake bank**
The mock flow: Lesen, then Hören, then Schreiben (each with its real timer and the exam-mode rules), then Sprechen. A break screen between modules. **No feedback during the mock**; one results screen at the end: points per module (raw and scaled), the total out of 100, and the pass check (60 total, 45 of the 75 written, 15 of the 25 oral), clearly labelled a practice estimate. Map the existing Sprechen rubric scores (task fulfilment, language; pronunciation not assessed) to a 0 to 25 estimate with a **documented, configurable formula**, and say plainly in the UI that the Sprechen score is a rough estimate and that pronunciation is not assessed. The dashboard: scores per skill over time, the last mocks, the mistake bank with a "retry my mistakes" practice set, and simple streak info (gentle, no pressure). Resume support: a refresh must not lose an in-progress attempt (autosave and restore).
*Verify:* a complete mock from start to results, including a refresh in the middle.

**M16: Testing and hardening (Playwright)**
- Add **Playwright** (TypeScript) E2E tests under `frontend/e2e/` or `e2e/` (pick one and justify). Run Chromium with fake media flags (`--use-fake-device-for-media-stream`, `--use-fake-ui-for-media-stream`, and `--use-file-for-fake-audio-capture` with a small German WAV checked into the repo, under 200 KB).
- Add a **test mode** (`APP_ENV=test` or `FAKE_PROVIDERS=true`) that swaps Groq and Piper for deterministic fakes, so the E2E suite needs no API key and no network. Never enable it in prod.
- Scenarios: login and consent; a Lesen set in exam mode including Teil 4 matching by click and by keyboard; Hören with the play-count limit; Schreiben with the word-counter and evaluation; a Sprechen text-mode exam with voices mocked; a full mock with refresh-and-resume; reduced-motion mode; a mobile viewport run; the seat cap.
- Also add: an `axe`-style accessibility check on the main screens (use `@axe-core/playwright`), a content lint test that fails if any served item breaks the A2 limits, and an answer-key leak test.
- Provide `npm run e2e` and a README section "How to run the full test suite". Write the tests so another agent (me, using Antigravity with Playwright) can run them and extend them without extra setup.
- A final hardening review: error states for missing Piper, missing voices, exhausted Groq quota, audio load failure, and a lost WebSocket. Update the README and the project documentation (what was built, challenges, test list, open `VERIFY:` items).

## 7. New or changed configuration (add to `.env.example`, with comments)

```
ALLOW_UNAPPROVED_CONTENT=false
CONTENT_DIR=./backend/content
CONTENT_MODEL=openai/gpt-oss-120b
SOLVER_MODEL=qwen/qwen3.8-27b
A2_MAX_AVG_SENTENCE_WORDS=14
A2_MAX_SENTENCE_WORDS=20

VOICES_DIR=./voices
VOICES_CONFIG=./backend/content/voices.json
PIPER_PYTHON=
PIPER_LENGTH_SCALE_HOEREN=1.2
PIPER_LENGTH_SCALE_SPEAKING=1.1
PIPER_TIMEOUT_SECONDS=15
AUDIO_CACHE_DIR=./audio_cache
AUDIO_CACHE_MAX_MB=500
HOEREN_PAUSE_BETWEEN_TURNS_MS=600
HOEREN_PAUSE_BEFORE_REPEAT_MS=4000

EXAM_TIMER_LESEN_MIN=30
EXAM_TIMER_HOEREN_MIN=30
EXAM_TIMER_SCHREIBEN_MIN=30
PASS_TOTAL=60
PASS_WRITTEN_MIN=45
PASS_ORAL_MIN=15
SCORE_SCALE_FACTOR=1.25
SPRECHEN_SCORE_FORMULA=default
FAKE_PROVIDERS=false
```

`.gitignore` additions: `voices/`, `audio_cache/`, `*.wav` except the one small E2E fixture, `exports/`.

## 8. What not to do

- No deployment work, Docker, tunnels or ffmpeg.
- No pronunciation scoring, no peer mode, no A1 or B1 content, no accounts beyond invite codes.
- Do not generate content during a live exam. Do not serve unapproved content in normal mode.
- Do not send answer keys to the client. Do not store audio recorded from users.
- Do not claim any affiliation with Goethe-Institut or telc, and do not present any score as official.

## 9. After each milestone, reply with

1. What you built (3 lines).
2. Files changed.
3. Exact commands to run and verify.
4. Test results (counts, any skipped).
5. Anything unverified, marked `VERIFY:`.
6. Risks or questions for me.

Start now by reading the existing code, then give me the plan for **M9** and wait for my "go".
