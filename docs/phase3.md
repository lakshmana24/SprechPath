> **Historical record:** This document describes the first exam profile (`de-goethe-a2`) and product state at the end of Phase 3; see `README.md` for the current profile-agnostic platform overview.

# Rumzhi — Phase 3 Summary & Architecture

**Date:** 2026-12-24  
**Scope Documented:** All Phase 3 milestones (`M20`–`M27`) evaluated against `docs/MASTER_PROMPT_PHASE3.md` (continuation of `docs/phase2.md`).  
**Brand Rule:** Plain `Rumzhi` is used across code, identifiers, package names, `<title>`, API, docs, and commits. The mixed-script visual wordmark `rumழி` appears exclusively in the rendered UI logo component (`BrandWordmark.tsx`).

---

## 1. Summary

Phase 3 rebranded the entire application to **Rumzhi**, refactored exam rules/paths/prompts into data-driven **exam profiles** (`de-goethe-a2` active; others listed as `Coming soon`), added batch content-generation tooling with duplicate/balance checks and unseen-first/LRU selection, introduced the **Warm Studio** design system (`tokens.css`, light/dark themes with anti-FOUC toggle, zero-dependency Radix-API-compatible UI primitives), replaced hash routing with a responsive History-API `AppShell` and unified History, lazy-loaded routes and Silero VAD/ONNX (cutting initial JS by ~69%), and shipped **ungraded real-life speaking Simulations** with 12 original A2 scenarios. Every score remains explicitly labelled as a **practice estimate, not an official result**.

---

## 2. Milestone Status (`M20`–`M27`)

| Milestone | Scope | Commit | Status | Key Evidence |
| --- | --- | --- | --- | --- |
| **M20: Rebrand to Rumzhi** | Rename identifiers, cookie (`rumzhi_session`), salt, logger (`rumzhi.*`), default DB (`rumzhi.db` with safe fallback to `sprechpath.db`), CSS prefix (`rz-`), localStorage keys, E2E titles, placeholder brand assets. | `830d81e` | **done** | `README.md`, `backend/app/db.py`, `backend/tests/test_report_and_db.py`, repo-wide scan clean |
| **M21: Exam profiles & catalog** | Data-driven `ExamProfile` + `prompts.json`, `git mv` content into `profiles/de-goethe-a2/` + `voices/de.json`, `catalog.json` (`Coming soon` placeholders), Alembic `0007_profile_id`, `GET /api/catalog`, `ProfileSelector.tsx`, header switcher. | `bcee9bf` | **done** | `backend/app/profiles.py`, `backend/alembic/versions/0007_profile_id.py`, `backend/tests/test_profiles.py` (incl. second dummy profile) |
| **M22: Content scale-up tooling** | `content_quality.py` (topic registry, near-duplicate/name checks, balance checker, persistent `DailyQuotaTracker`), Alembic `0008_session_cards`, unseen-first + LRU selection (`choose_next_set_id`, `pick_session_cards`), `generate-batch`, `generate-cards`, `review-queue`, user-only `approve-set`, `render-audio --pending`. | `2204d3f` | **done** | `backend/app/content_quality.py`, `backend/app/tools/content.py`, `backend/tests/test_content_scaleup.py` (batch 1 drafts remain uncommitted/unapproved) |
| **M23: Design system & brand** | Direction C (Warm Studio, Guided Daylight) with purple brand palette (`#6D28D9` light / `#7C3AED` dark buttons, warm cream `#FBF6EE` / warm espresso `#161311`), distinct module accents (Sprechen rose `#9E1B4C`/`#FDA4AF`), anti-FOUC theme toggle, `BrandWordmark.tsx`, SVG favicon/icon/OG, zero-dep accessible wrappers (`RadixPrimitives.tsx`), dev-only `/design` showcase. | `d094749` | **done** | `frontend/src/styles/tokens.css`, `frontend/src/components/ui/`, `frontend/src/components/DesignShowcase.tsx`, `frontend/public/*.svg` |
| **M24: App shell, routing & pages** | Zero-dep History-API router with legacy `#...` redirects, responsive `AppShell` (7 desktop links, 375 px bottom bar + `More` drawer, distraction-free exam mode), `GET /api/history` unified timeline, new pages (`MockExamsPage`, `SimulationsPage`, `CommunityPage`, `AboutPage`). | `c6f9dda` | **done** | `frontend/src/lib/router.ts`, `frontend/src/components/AppShell.tsx`, `backend/tests/test_unified_history.py`, E2E M24 |
| **M25: Re-skin & bundle split** | Dynamic `@ricky0123/vad-web` import + `React.lazy()`/`Suspense` across routes/players (initial JS `864.65 kB` → `268.02 kB`, Vite warning gone), Warm Studio re-skin of `Login`/`Consent`/`Lobby` + semantic CSS mappings, `strings.ts`, `ttsVoiceLang` threaded into `HoerenPlayer`. | `e484503` | **done** | `frontend/src/lib/audio.ts`, `frontend/src/lib/strings.ts`, `frontend/src/App.tsx`, `frontend/src/index.css` |
| **M26: Simulations** | `SimulationSession` sharing `TalkShareTracker`/brevity/language helpers with `ExamSession`, 12 original A2 scenario JSONs (all `machine_checked`), Alembic `0009_session_kind`, `GET /api/simulations`, `GET /api/simulations/{id}`, `WS /ws/simulation/{id}` sharing `SessionLimiter`, `SimulationsPage`, lazy `SimulationRoom` + `SimulationReportView`, Dashboard & History integration. | `c3ecac1` | **done** | `backend/app/simulations.py`, `backend/content/profiles/de-goethe-a2/simulations/`, `backend/tests/test_simulations.py`, `frontend/src/components/SimulationRoom.tsx`, E2E M26 |
| **M27: Tests, docs & hardening** | Clean duplicate/unscoped `.text-slate-*` block in `index.css`, rename stale M23 E2E title, add M27 E2E coverage (mobile `More` drawer, dark-mode shell Axe, `#mock=`/`#lesen=` redirects, reduced motion), write `docs/phase3.md`, update `README.md`, rebuild `dist/`. | *(this commit)* | **done** | `docs/phase3.md`, `README.md`, `frontend/src/index.css`, `frontend/e2e/exam.spec.ts` |

### Deviations & Constraints Applied
- **Zero new npm dependencies:** `npm install` was blocked on this network, so `frontend/src/components/ui/RadixPrimitives.tsx` implements the exact Radix-compatible API (`Dialog`, `Select`, `Tabs`, `Tooltip`, `TooltipProvider`) using native `<dialog>.showModal()`, native `<select>`, ARIA `Tabs` with arrow/Home/End keys, and hover/focus `Tooltip` with `aria-describedby` + `Esc`.
- **System fonts pending fontsource install:** `BrandWordmark` renders `rumழி` as plain text with `skewX(-10deg)` and purple Tamil glyph via CSS font tokens ready to swap to self-hosted `Unbounded` and `Noto Sans Tamil` later without changing component APIs. Zero external CDN/font requests are made.
- **18+ notice placement:** Shown strictly in two UI locations (`Consent.tsx` and `AboutPage.tsx`) — never in headers, hero chips, or footers.
- **Content approval boundary:** No generated sets, cards, or simulation scenarios were marked `"approved"` by the agent.

---

## 3. New & Updated Modules (Phase 3)

### Backend (`backend/app/`)
| File | Purpose |
| --- | --- |
| `backend/app/profiles.py` | `CatalogFile`, `ExamProfile`, `ProfilePromptPack`, profile/catalog loaders, path helpers (`resolve_content_dir`, `resolve_simulations_dir`, `resolve_voices_config_path`). |
| `backend/app/content_quality.py` | `topic_registry.json` duplicate/near-duplicate & overused-name checks, answer-key balance checker, persistent `DailyQuotaTracker`. |
| `backend/app/simulations.py` | `SimulationScenario`, `SimulationSession`, seeded gender-matched persona voice selection, live goal tracking, ungraded `SimulationReport` generator (retry + fallback + `filter_spoken_mistakes`). |
| `backend/app/progress.py` | Extended with `get_unified_history()` (attempts + exams + simulations + mocks, type/date filters, `_ensure_utc()`), and `simulations` summary on dashboard (kept separate from `skills["sprechen"]`). |
| `backend/app/tools/content.py` | Extended CLI: `seed-registry`, `generate-batch` (cap `<= 3`), `generate-cards`, `review-queue`, `export-review`, user-only `approve-set`, `render-audio --pending`. |

### Frontend (`frontend/src/`)
| File | Purpose |
| --- | --- |
| `frontend/src/styles/tokens.css` | Light (warm cream) & dark (warm espresso) `--rz-*` CSS tokens for color, typography, spacing, radius, shadows, motion, and z-index. |
| `frontend/src/lib/theme.ts` | Anti-FOUC theme persistence (`rumzhi_theme`) and `prefers-color-scheme` sync. |
| `frontend/src/lib/router.ts` | Zero-dependency History-API router (`parseRoute`, `routeToPath`, `navigateTo`, `hashToPath` legacy redirects). |
| `frontend/src/lib/strings.ts` | Centralized English UI copy strings ready for future localization. |
| `frontend/src/components/ui/RadixPrimitives.tsx` | Zero-dependency accessible `Dialog`, `Select`, `Tabs`, `Tooltip`, `TooltipProvider` wrappers. |
| `frontend/src/components/ui/Primitives.tsx` & `FeedbackPrimitives.tsx` | `Button`, `IconButton`, `Card`, `Badge`, `Input`, `Textarea`, `Table`, `Skeleton`, `EmptyState`, `ErrorState`, `PageHeader`, `Toast`. |
| `frontend/src/components/ui/BrandWordmark.tsx` & `ThemeToggle.tsx` | Skewed `rumழி` wordmark (`aria-label="Rumzhi"`) and accessible light/dark toggle. |
| `frontend/src/components/AppShell.tsx` | Desktop nav bar (7 items), 375 px mobile bottom bar + `More` drawer, distraction-free mode during live exams/simulations. |
| `frontend/src/components/ProfileSelector.tsx` | Cascading Language → Exam → Level selector (`Coming soon` options disabled). |
| `frontend/src/components/MockExamsPage.tsx` | Format/timing overview, past mock history, and `"Start full mock"` CTA. |
| `frontend/src/components/SimulationsPage.tsx` | Category-filtered scenario catalog (honest empty state when `ALLOW_UNAPPROVED_CONTENT=false` and none approved). |
| `frontend/src/components/SimulationRoom.tsx` | Lazy-loaded briefing screen, live roleplay room (`AnimatedExamStage` single-persona mode, goals checklist, local `"Help me"` hints, dynamic `VoiceCapture`, typed fallback, end `Dialog`), and reusable `SimulationReportView`. |
| `frontend/src/components/CommunityPage.tsx` | Static `"Coming soon"` placeholder with zero forms or backend calls. |
| `frontend/src/components/AboutPage.tsx` | Product overview, scoring/estimate explanation, 18+ notice, privacy summary, and OSS license list. |
| `frontend/src/components/DesignShowcase.tsx` | Dev-only `/design` route showcasing all tokens and components in both themes. |

---

## 4. API & Data Model Changes

### New / Updated Endpoints (`backend/app/main.py`)
| Method / Proto | Path | Auth | Purpose |
| --- | --- | --- | --- |
| `GET` | `/api/catalog` | Cookie | Returns `default_profile_id`, `catalog` (with `available` flags), and public `profiles` metadata. |
| `GET` | `/api/history` | Cookie | Unified newest-first timeline across attempts, Sprechen sessions, mocks, and simulations (`?profile=&kind=&days=`). |
| `GET` | `/api/simulations` | Cookie | Prompt-free list of servable scenarios for `?profile=` honoring `ALLOW_UNAPPROVED_CONTENT`. |
| `GET` | `/api/simulations/{scenario_id}` | Cookie | Single scenario briefing (`400` invalid ID, `403` unapproved, `404` missing). |
| `WS` | `/ws/simulation/{scenario_id}` | Cookie (+ shared seat cap) | Live simulation session (`start`, `user_text`, WAV bytes, `interim`, `repeat`, `end`; emits `state`, `user_final`, `bot`, `sim_report`, `error`). |
| *(updated)* | `/api/modules`, `/api/attempts`, `/api/mock`, `/api/overview`, `/api/progress`, `/api/mistakes/retry`, `/api/sessions`, `/ws/exam` | Cookie | Accept optional `profile` query/body field defaulting to `DEFAULT_PROFILE_ID`. |
| *(updated)* | `/api/sessions/{id}/report` | Cookie (owner) | Includes `session.kind` (`exam`/`simulation`) and `session.scenario_id` so `/report/:id` renders `SimulationReportView` for simulations. |

### Alembic Migrations (`0007`–`0009`)
1. `0007_profile_id` (`0006_mock_exams` → `0007_profile_id`) — Adds indexed `profile_id` (`String(64)`, default `"de-goethe-a2"`) to `attempts`, `sessions`, and `mock_exams`.
2. `0008_session_cards` (`0007_profile_id` → `0008_session_cards`) — Adds nullable `card_assignment_json` (`Text`) to `sessions` for unseen-first / LRU speaking card rotation.
3. `0009_session_kind` (`0008_session_cards` → `0009_session_kind`, **head**) — Adds indexed `kind` (`String(16)`, default `"exam"`) and nullable indexed `scenario_id` (`String(64)`) to `sessions`.

---

## 5. Exam Profiles, Catalog & How to Add a New Profile

### Layout
- `backend/content/catalog.json` — Top-level list of `languages → exams → levels` with `profile_id` and `available: true | false`.
- `backend/content/profiles/<profile_id>/profile.json` — Declares display titles, module parameters (`parts`, `expected_items`, `timer_minutes`, `max_raw`, `max_scaled`), scoring/pass thresholds, language readability limits, STT/TTS locale codes, voice pool metadata path, prompt pack path, and content/card/simulation subdirectories.
- `backend/content/profiles/<profile_id>/prompts.json` — All language- and exam-specific LLM system/user prompts, role intros, brevity retries, report prompts, and content-generation/solver prompts.
- `backend/content/voices/<lang>.json` — Per-language voice gender and display metadata mapping to ONNX files in `voices/`.

### Adding a New Exam Profile
1. Create `backend/content/profiles/<new-id>/` with `profile.json`, `prompts.json`, and content subdirectories (`lesen/`, `hoeren/`, `schreiben/`, `sprechen/`, `simulations/`).
2. Add or point `voices.config_path` to `backend/content/voices/<lang>.json`.
3. Add the matching language/exam/level entry in `backend/content/catalog.json` with `"available": true`.
4. Run `backend/tests/test_profiles.py` as a pattern to verify loading, scoring scale, and key-free serving. No engine changes are required for standard module structures.

---

## 6. Content Status Counts

From `python -m app.tools.content status` on 2026-12-24:

| Module / Bank | Total | Approved | Machine Checked | Needs Fix | Draft | Rejected |
| --- | --- | --- | --- | --- | --- | --- |
| `lesen/set1..set3` | `60` | `60` | `0` | `0` | `0` | `0` |
| `lesen/set4..set10` *(unapproved drafts)* | `131` | `0` | `0` | `131` | `0` | `0` |
| `hoeren/set1..set3` | `60` | `60` | `0` | `0` | `0` | `0` |
| `hoeren/set4..set10` *(unapproved drafts, emojis + audio cached)* | `139` | `0` | `10` | `129` | `0` | `0` |
| `schreiben/set1..set3` | `6` | `6` | `0` | `0` | `0` | `0` |
| `schreiben/set4..set10` *(unapproved drafts)* | `14` | `0` | `0` | `14` | `0` | `0` |
| `sprechen/a2_cards.json` | `30/30` T1, `25/25` T2, `15/15` T3 | T1 1–12, T2 1–10, T3 1–6 existing; remainder unapproved drafts | — | — | — | — |
| `simulations/*.json` (12 scenarios) | `12` | `0` | `12` | `0` | `0` | `0` |

> Targets configured in `.env.example` are all drafted (`lesen=10/10`, `hoeren=10/10`, `schreiben=10/10`, `teil1=30/30`, `teil2=25/25`, `teil3=15/15`, `simulations=12/12`). Quota used on 2026-12-24: `234/300` (`66` remaining). Review sheets exported to `exports/*_review.md`.

---

## 7. Bundle Size & Test Results

- **Initial JS bundle split (M25 → M26):** `864.65 kB` (gzip `240.47 kB`) → **`272.42 kB`** (gzip **`82.57 kB`**), lazy VAD/ONNX `451.03 kB`, lazy `SimulationRoom` `15.76 kB` (gzip `4.55 kB`); Vite `>500 kB` chunk warning eliminated.
- **Automated suites (final M27 run, 2026-12-24):**
  - **Backend `pytest`:** **86 passed, 0 failed** (covers `test_profiles.py` including second dummy profile, `test_content_scaleup.py`, `test_unified_history.py`, `test_simulations.py` 5/5 including migration `0009`, `test_content_lint_and_hardening.py` 5/5 after replacing `*.png` draft icons with Unicode emojis, plus Phase 1 & 2 suites).
  - **Live provider & Piper checks (2026-12-24):**
    - `python -m app.tools.check_providers`: all `[OK]` (`openai/gpt-oss-120b` `1094 ms`, `openai/gpt-oss-20b` `449 ms`, `qwen/qwen3.8-27b` `429 ms`, `whisper-large-v3-turbo` `244 ms`).
    - `.venv-piper` verified working; `render-audio --pending` synthesized all clips for `hoeren/set4–set10` into `audio_cache/`.
  - **Frontend:** `tsc -b --noEmit` **0 errors**, `eslint .` **0 errors / 0 warnings**, `vitest run src` **7/7 passed** (3 files), `vite build` **OK, zero warnings** (`dist/assets/index-Bn_HaHeg.js` `272.42 kB` / gzip `82.56 kB`).
  - **Playwright E2E + `@axe-core/playwright`:** **11/11 passed** (2.6m), including M24 nav/hash, M23 light/dark `/design`, M26 full simulation flow, and M27 mobile `More` drawer / dark-mode shell Axe / `#mock=` & `#lesen=` redirects / reduced motion.

---

## 8. `VERIFY:` Items

- `VERIFY:` User review & approval of draft sets (`lesen`/`hoeren`/`schreiben` `set4–10`, Sprechen cards `t1_13..30`, `t2_11..25`, `t3_07..15`, and 12 simulation scenarios) using `exports/*_review.md` and `approve-set` before setting `ALLOW_UNAPPROVED_CONTENT=false`. Note some sets generated slightly below 20 items (`lesen/set6`: 19, `set7`: 17, `set9`: 16, `set10`: 19; `hoeren/set9`: 19).
- `VERIFY:` Optionally audition and add `de_DE-karlsson-low` and `de_DE-pavoque-low` (present in `voices/`) to `backend/content/voices/de.json`, and run a live browser voice walkthrough with `TTS_PROVIDER=piper` + `PIPER_PYTHON=./.venv-piper/Scripts/python.exe`.
- *(Done)* `RadixPrimitives.tsx` now wraps `@radix-ui/react-{dialog,select,tabs,tooltip}`, and `main.tsx` / `tokens.css` load self-hosted `Unbounded` (`latin-700`) and `Noto Sans Tamil` (`tamil-700`) via `@fontsource`.
- `VERIFY:` Live Groq LLM/STT simulation walkthrough in Chrome/Edge (E2E ran with `FAKE_PROVIDERS=true` and typed fallback).
- `VERIFY:` Non-Windows personal laptop setup (`COOKIE_SECURE=true` behind HTTPS) and official Goethe A2 `Modellsatz` Schreiben examiner sheet wording carried forward from `docs/phase2.md`.
