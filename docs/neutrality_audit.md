# Neutrality Audit (M30)

**Date:** 2026-12-30  
**Scope:** Case-insensitive repository-wide scan for `goethe`, `german`, `deutsch`, `lesen`, `hören`/`hoeren`, `schreiben`, `sprechen`, `telc`, `a2`, `sprechpath`, `speaking-only`, and `learner`/`beginner`/`student`.  
**Initial scan summary:** `127` files with hits (`3,249` line hits), excluding `.git`, `node_modules`, `.venv`, `.venv-piper`, `dist`, `exports`, `audio_cache`, `voices`, `test-results`, `playwright-report`, binary artifacts, `package-lock.json`, and `.env`.

---

## Classification Key

- **(a) Profile data or profile-specific logic (allowed):** Content, catalogs, voice metadata, migrations, and active profile-coupled compatibility identifiers scheduled to move behind the profile interface in **M31**.
- **(b) Generic code, comment, docstring, test name, or UI string (neutralised in M30):** Updated to profile-neutral terms (`exam profile`, `module`, `practice session`, `speaking module`, `target language`, `user`, `official exam provider`).
- **(c) Documentation:** Historical milestone records marked with a top banner (`docs/phase2.md`, `docs/phase3.md`); `README.md` rewritten from scratch.

---

## (a) Profile Data, Migrations & Historical Records (Allowed)

| Path | Hits | Terms | Reason |
| --- | --- | --- | --- |
| `backend/content/profiles/de-goethe-a2/**` | ~1,300+ | `goethe`, `german`, `deutsch`, `lesen`, `hören`/`hoeren`, `schreiben`, `sprechen`, `telc`, `a2`, `learner`, `student` | First exam profile (`de-goethe-a2`) data, prompts, content sets, cards, topic registry, and simulation scenarios. |
| `backend/content/catalog.json` | 17 | `goethe`, `german`, `deutsch`, `telc`, `a2` | Catalog entries listing available and coming-soon profiles. |
| `backend/content/voices/de.json` | — | `de` | Language-specific Piper voice metadata. |
| `backend/alembic/versions/0004..0008_*.py` | 12 | `goethe`, `a2`, `hören`, `lesen`, `schreiben`, `sprechen` | Immutable historical Alembic migrations (do not rewrite applied migrations). |
| `backend/app/profiles.py` | 14 | `goethe`, `a2`, `lesen`, `hoeren`, `schreiben`, `sprechen` | Profile schema and compatibility loader (will become profile package in M31). |
| `docs/phase2.md`, `docs/phase3.md` | 165 | Historical references | Historical records; top notice banner added in M30, contents preserved unchanged. |
| `docs/MASTER_PROMPT*.md`, `docs/draft1.md`, `docs/GEMINI.md` | 139 | Historical prompts/notes | Immutable historical specifications. |
| `.gitignore` | 1 | `german` | Preserves E2E fixture path `!frontend/e2e/fixtures/german_sample.wav`. |

---

## (b) Generic Code, Comments, Docstrings, UI & Tests

### Neutralised in M30 (now enforced strictly by `scripts/check_neutral.py`)
| Path | What Changed |
| --- | --- |
| `backend/pyproject.toml` | Package description updated to profile-neutral platform summary. |
| `.env.example` | Section comments neutralised (`level readability checks`, removed phase labels). |
| `frontend/src/components/AboutPage.tsx` | Generic module descriptions & `"any official exam provider"` disclaimer. |
| `frontend/src/components/AppShell.tsx` | Footer disclaimer neutralised to `"any official exam provider"` (M31 wires profile provider name). |
| `frontend/src/components/CommunityPage.tsx` | `"other adult learners"` → `"other users"`. |
| `frontend/src/components/Consent.tsx` | `"adult learners"` → `"adult users"`, neutral exam provider disclaimer. |
| `frontend/src/components/ExamRoom.tsx` | Renamed `missingGermanVoice` → `missingTargetVoice`; neutralised mic/input/fallback labels using `ttsVoiceLang`. |
| `frontend/src/lib/speech.ts` | Renamed `getGermanVoices` → `getTargetLanguageVoices` and `hasGerman` → `hasTargetVoice`; default prefix `"en"`. |
| `frontend/src/lib/strings.ts` | `disclaimerShort` neutralised to `"any official exam provider"`. |

### Partially Neutralised in M30 (docstrings/UI cleaned; live API/DB identifiers allowlisted until M31)
| Path | Neutralised in M30 | Remaining Compatibility Identifiers (tracked for M31) |
| --- | --- | --- |
| `backend/app/db.py` | Neutralised `learner` and `Goethe A2` docstrings. | `_LEGACY_DB_FILENAME`, `default="de-goethe-a2"`, `lesen_attempt_id`/`hoeren_attempt_id`/`schreiben_attempt_id`/`sprechen_session_id` DB columns (no destructive rename). |
| `backend/app/attempts.py`, `content_bank.py`, `hoeren_audio.py`, `schreiben.py`, `exam.py`, `mock_exam.py`, `report.py`, `simulations.py`, `voices.py`, `main.py`, `providers/fakes.py`, `tools/voices.py` | Docstrings, disclaimers, and generic fallback copy neutralised; `learner` replaced in docstrings/comments/fallback text. | Live API module keys (`"lesen"`, `"hoeren"`, `"schreiben"`, `"sprechen"`), default profile ID `"de-goethe-a2"`, existing Python type/function names, and target-language sample strings slated to move into the profile package in M31. |
| `backend/app/config.py`, `content_quality.py`, `progress.py`, `prompts.py`, `tools/content.py`, `tools/check_providers.py` | Tracked in allowlist. | Environment/settings keys & default profile paths (`de-goethe-a2`) awaiting M31 profile extraction. |
| `frontend/src/components/Cards.tsx`, `Dashboard.tsx`, `DesignShowcase.tsx`, `History.tsx`, `SimulationRoom.tsx` | Removed hardcoded `Goethe`/`A2`/`German` UI labels & tips; `Cards` hints now generic. | Module keys/CSS token names (`--rz-lesen`, etc.) and profile-driven routes slated for M31. |
| `frontend/src/App.tsx`, `Lobby.tsx`, `MockExamRunner.tsx`, `MockExamsPage.tsx`, `LesenPlayer.tsx`, `HoerenPlayer.tsx`, `SchreibenPlayer.tsx`, `ui/Primitives.tsx`, `lib/ws.ts`, `lib/router.ts`, `lib/router.test.ts`, `index.css`, `styles/tokens.css` | Tracked in allowlist. | Existing route names (`/lesen/:id`, `/hoeren/:id`, `/schreiben/:id`, `/sprechen`), TypeScript union types, and player filenames slated for M31 dynamic profile modules. |
| `backend/tests/**`, `frontend/e2e/**`, `frontend/playwright.config.ts` | Kept intact so all regression tests continue passing against `de-goethe-a2`. | Will migrate generic assertions as M31–M37 progress; `backend/tests/test_neutrality.py` enforces `scripts/check_neutral.py`. |

---

## (c) Documentation

| Path | Action in M30 |
| --- | --- |
| `README.md` | Rewritten from scratch with profile-neutral platform definition, features, setup, tests, and status (`de-goethe-a2` listed only as the first available profile example). |
| `docs/phase2.md` | Added 1-line historical record notice at the top; body untouched. |
| `docs/phase3.md` | Added 1-line historical record notice at the top; body untouched. |
| `docs/neutrality_audit.md` | Created this audit. |

---

## Guard Configuration

`scripts/check_neutral.py` runs both standalone (`python scripts/check_neutral.py`) and inside `pytest` (`backend/tests/test_neutrality.py`). Any newly introduced forbidden term outside the explicit allowlist fails the test suite immediately.
