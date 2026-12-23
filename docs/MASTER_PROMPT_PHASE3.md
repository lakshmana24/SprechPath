# Master Prompt, Phase 3: Rebrand, Exam Profiles, Navigation, Design System, Simulations, More Content

Paste this whole file into Antigravity. Keep a copy in the repo as `docs/MASTER_PROMPT_PHASE3.md`. It continues the project after Phase 2 (see `docs/phase2.md`, `docs/MASTER_PROMPT.md` and `docs/MASTER_PROMPT_PHASE2.md`). All earlier rules still apply unless this document changes them.

---

## 0. How you must work

1. **Read first.** Read `docs/phase2.md`, `README.md`, the backend, the frontend and the tests before planning. Build on what exists.
2. **Plan first, then wait for my "go".** Before each milestone, write a short plan: files, decisions, risks, anything you will rename or move. After the milestone: tests, "how to verify" commands, then stop and wait for my review. Never start the next milestone on your own.
3. **Nothing hardcoded.** Languages, exams, levels, timers, scoring rules, limits, names, paths and prompts live in config files, profile files or content files. Add every new `.env` key to `.env.example`.
4. **Flat and minimal.** No new framework or library unless you justify it in the plan (purpose, size, licence, alternatives) and I approve it.
5. **Production-quality code.** Type hints, docstrings, structured logging, tests. All existing tests must keep passing (backend, Vitest, Playwright), and you must update tests that legitimately change.
6. **Be honest.** Mark anything you could not verify with `VERIFY:`. If something in this document conflicts with the code, tell me.
7. **Git:** one commit per milestone with a clear message. Do not push. Never commit `.env`, `*.db`, `voices/`, `audio_cache/`, `exports/`, or generated test output.
8. **Content approval belongs to me only.** You must **never** run `approve`, never edit a `status` field to `approved`, and never mark generated items as approved in any other way. Generated content stays `machine_checked` or `needs_fix` until I approve it.
9. **Scope guard:** no deployment, Docker, tunnels, ffmpeg, accounts or authentication changes, paid services or services that need a card. The user count stays under 3, and the display-name identity model stays for now.

## 1. Product name and brand rules

- The product is called **Rumzhi** (pronounced "rum-zhee"). Its logo wordmark combines the Latin letters **RUM** with the Tamil syllable **ழி**, written **RUMழி**.
- **Use plain `Rumzhi` everywhere in code, identifiers, package names, file names, URLs, config and documentation text.** Use the mixed-script **RUMழி** only as the visual wordmark (logo, header, favicon, social image). Give the wordmark an accessible name of "Rumzhi".
- **Do not explain, translate or justify the name anywhere** in the code, comments, README, docs, commit messages, About page, meta tags or UI copy. No origin story, no dedication, no etymology. The About page describes the product only.
- The name must not include or imply "Goethe", "telc" or any exam body. Exam names appear only as plain descriptive text (for example "Practice for Goethe-Zertifikat A2") with a visible non-affiliation notice. Keep the existing "practice estimate, not an official result" and 18+ notices.

## 2. Goals of this phase

1. Rebrand the whole app to Rumzhi.
2. Make exams data-driven through **exam profiles**, with a language, exam and level selector at entry. Only `German · Goethe-Zertifikat · A2` is available. The other entries are visible but disabled ("Coming soon").
3. Increase the number of content sets, with all new content waiting for my review.
4. Add a **Simulations** section: real-life scenarios where the learner speaks with an AI persona.
5. Build a polished, professional UI with a real design system, new navigation and an app shell.
6. Keep every existing feature working: Lesen, Hören, Schreiben, Sprechen, Full Mock, Dashboard, History, Mistake Bank.

## 3. Milestones. Plan first, stop after each.

### M20: Rebrand to Rumzhi (mechanical, test-guarded)
Rename every product identifier from the old name to Rumzhi: UI titles and copy, `<title>` and meta tags, README and docs titles (leave the old `docs/MASTER_PROMPT*.md` files unchanged as history), package names, the session cookie name and its signing salt, the logger name, the default SQLite file name, the CSS class prefix (`sp-` to `rz-`), localStorage keys, E2E test names, and comments. Keep hash route names working. Document in the README that existing sessions will be logged out and how to rename the existing database file (or provide a safe one-time fallback that finds the old file if the new one is absent). Add placeholder brand assets that M23 will replace: a simple SVG wordmark, a favicon and the app title. Fix the stale README header. *Verify:* a repository-wide search for the old name finds only the unchanged historical docs; all tests pass.

### M21: Exam profiles and the entry selector
- **Profile architecture.** Introduce an exam profile, identified like `de-goethe-a2`. A profile file declares: language code, exam, level, display names, which modules exist and their structure parameters (parts, item counts, timers), scoring and pass rules (scale factor, thresholds), language-level text limits, STT and speech-recognition locale, TTS language, the voice pool file, the prompt pack, the content directory, and an `available` flag. Move the current Goethe A2 and German-specific constants out of generic code into this profile and its prompt pack. **Adding a future exam must be mostly data and prompts, not engine changes.**
- **Content layout.** Restructure content by profile, for example `backend/content/profiles/de-goethe-a2/{lesen,hoeren,schreiben,sprechen,simulations}`, with loaders reading the profile's path. Use `git mv` and keep history. The Piper voices stay in `voices/`, with a per-language voice metadata file.
- **Catalog.** A `catalog` lists every language, exam and level with `available: true/false`. Besides German Goethe A2 (available), include as "Coming soon" placeholders: German Goethe B1, German telc A2, English IELTS, French DELF A2. Do not implement them and do not promise dates.
- **Data.** Add a `profile_id` column (default `de-goethe-a2`) to `attempts`, `sessions` and `mock_exams` through an Alembic migration, and thread it through the API (`GET /api/catalog`, and an optional `profile` field that defaults to the current profile).
- **Selector UI.** After login and consent, show an entry screen with three cascading dropdowns: Language, Exam, Level. Unavailable choices are visible but disabled with a "Coming soon" badge. The choice is remembered in the browser and also shown in a header switcher. Keep it accessible (native or fully keyboard-operable select).
- *Verify:* the app behaves exactly as before with the profile `de-goethe-a2`; a second dummy profile used only in tests proves the engine does not hardcode German A2; all tests pass.

### M22: Content scale-up (runs in parallel with my review; generation only after my "go")
**Targets (configurable):** Lesen 10 sets, Hören 10 sets, Schreiben 10 sets, Sprechen cards 30 Teil 1 sets, 25 Teil 2 topics and 15 Teil 3 scenarios, and 12 simulation scenarios (see M26).
- Extend the content tools: `generate-batch` (resumable, quota-aware, with a daily request budget `CONTENT_DAILY_REQUEST_BUDGET` and backoff, so the free Groq limits are never exceeded), a topic registry that rejects duplicates and near-duplicates (same topic, names or situations), balance checks (answer-position spread a/b/c, topic variety across a set and across sets), and a `review-queue` command that lists what waits for me. Add `export-review` output per set with the key, rationale, solver result and flags. Add an `approve-set` command **for my use only**, and print the standard reminder that the agent must not run it.
- Selection logic: Lesen, Hören, Schreiben and Sprechen picks (including inside the Full Mock) prefer **sets the signed-in display name has not completed yet**, then the least recently used.
- Pre-render the Hören audio for new sets with the existing `render-audio` command, in batches.
- Generate in batches of at most 3 sets per run, report what was produced, then stop so I can check quota use. The existing sets stay approved. New sets stay unapproved.
- *Verify:* `status` shows the new sets waiting for review; the duplicate and balance checks have tests; the selection logic is tested with a fake attempt history.

### M23: Design direction and design system
1. **Research and propose first.** Study current, well-regarded product UIs as references for principles only. Suggested starting points: Linear, Stripe (dashboard and docs), Vercel, Cal.com, Notion, Duolingo, Khan Academy. Do not copy any site's assets, logos, illustrations or exact layouts. Produce **three distinct visual directions** for the Home screen (desktop and 375 px mobile), each as a small real prototype you screenshot with Playwright, with a one-paragraph rationale. Each direction must define: palette (with accessible contrast), type pairing, spacing and radius scale, elevation, iconography, motion style, and how the four skill accents (Lesen, Hören, Schreiben, Sprechen) and the Mock and Simulation accents fit. **Stop and wait for me to choose.**
2. **After my choice, build the design system:** design tokens as CSS variables (colour, type scale, spacing, radius, shadow, motion durations, z-index), light and dark themes, and a small internal component set: Button, IconButton, Card, Badge, Tabs, Select, Input, Textarea, Dialog, Tooltip, Toast, Table, ProgressBar, Skeleton, EmptyState, ErrorState, and PageHeader. You may use accessible headless primitives (for example Radix) if you justify them in the plan. No heavy UI kit.
3. **Brand assets.** Final wordmark **RUMழி** as SVG with the text converted to outlines, so no font file is needed to display it. A favicon set, a social preview image, and the app icon. Use only original shapes. Bundle UI fonts locally (for example via `@fontsource` packages), with no external CDN. If a Tamil font is needed for any UI text, subset it.
4. Offer three tagline options that are **not** German-specific and do not mention the name's meaning, and wait for my pick.
- Requirements: WCAG AA contrast, visible focus, keyboard operation, `prefers-reduced-motion` respected (keep the existing behaviour), 44 px touch targets, no layout shift on load, respect `prefers-color-scheme`.
- *Verify:* a `/design` route (dev only, not in production builds) shows every token and component in both themes; the Axe check passes on it.

### M24: App shell, navigation and new pages
- **App shell** with the final brand header, the language/exam/level switcher, a theme toggle and the account area (display name, sign out).
- **Navigation (desktop top or side bar, mobile bottom bar or drawer):** **Home** (practice: the four skills), **Mock Exams**, **Simulations**, **Dashboard**, **History**, **Community**, **About**. Show the active item, support keyboard navigation, and keep it responsive.
- **Routing.** Replace hash routing with real routes (propose React Router or equivalent in your plan, with a justification), keeping deep links, refresh-and-resume for every in-progress attempt, and backwards compatibility for old `#...` links via a redirect.
- **Pages:**
  - **Mock Exams:** a hub explaining the format and timing, past mock results, and a "Start full mock" action.
  - **Simulations:** a catalog page, populated in M26 (until then an empty state).
  - **Dashboard:** keep the existing content, restyled.
  - **History:** **one unified history** of everything (Lesen, Hören, Schreiben attempts, Sprechen sessions, mocks, simulations) with filters by type and date, and links to each result.
  - **Community:** a polished "Coming soon" page that only describes the future idea in neutral terms (practising with other learners). No backend, no sign-up form, no data collection. The nav item carries a "Soon" badge.
  - **About:** what the product is, how each module works, how scores and the Sprechen estimate work, the practice-estimate and non-affiliation notices, a privacy summary (what is stored and what is not), and an open-source components list with licences. **No story about the name, the author's motivation or any dedication.**
- *Verify:* every nav item works on desktop and mobile; old hash links redirect; refresh keeps in-progress attempts; Axe passes on each page.

### M25: Re-skin all existing modules and performance
Apply the design system to Login, Consent, the entry selector, Home, Lesen, Hören, Schreiben, the Sprechen room, the Full Mock flow (including break screens and results), Dashboard, History, Report and all empty, loading and error states. Keep every behaviour and every animation that exists, and bring them onto the shared motion tokens. Split the JavaScript bundle (lazy-load the exam players, the Silero VAD and the ONNX runtime only when a speaking screen opens) and report before and after sizes. Review copy for consistent, clear, professional language (English UI strings stay in one place, ready for later translation). *Verify:* the updated E2E suite passes; the Vite build warning is gone or explained; visual checks on desktop and 375 px.

### M26: Simulations (real-life speaking scenarios)
A section where the learner speaks with an AI persona in an everyday situation, at the active profile's level (A2 for now). It is practice, not an exam: **no points and no pass or fail**.
- **Scenario catalog.** Original scenario files per profile, each with: `id`, title, category, setting, persona (role, a name list, `register` du or Sie), the learner's role, 3 to 4 **goals** (a checklist of communicative tasks), an opening line, a maximum number of learner turns, 5 to 8 optional **hint phrases**, estimated minutes, and difficulty. Categories: Housing, University, Daily life, Health, Travel and Work.
- **12 starting scenarios** (original situations, all A2-appropriate): ordering in a restaurant; viewing a flat and talking to the landlord; asking a university professor a question in office hours; a neighbour and a noise problem; meeting a fellow student for a study group; agreeing house rules with a new flatmate; buying bread and groceries; buying a train ticket; registering your address at the city office; opening a bank account; a visit to the doctor; a part-time job interview.
- **Engine.** Reuse what exists (the WebSocket pipeline, VAD, Whisper, LLM router, Piper voices, brevity check, talk-share nudges, prompt-injection protection) through a `SimulationSession` that shares code with `ExamSession` where sensible, without breaking the exam flow. The persona's voice and name come from the voice pool and match gender, with a seeded random choice per session. The persona stays in role, speaks short A2 German, and helps the learner along if they are stuck. Share the seat cap with the exam.
- **Learner support.** A scenario briefing screen (situation, who you talk to, your goals, key phrases), a live goals checklist during the conversation, a "Help me" button that reveals the next hint phrase from the scenario file (no AI call), the live transcript, and the animated persona stage that already exists for the Full Mock.
- **End of simulation.** One strict-JSON LLM report (validated, one retry, safe fallback): goals achieved or not with a quote as evidence, up to 3 corrections from spoken language only (use the existing STT artifact filter), 5 useful phrases for this situation, a plain-language summary, and talk share. Pronunciation stays "Not assessed in this version".
- **Data.** Add `kind` (`exam` or `simulation`) and `scenario_id` to `sessions` through a migration. Simulations appear in the unified History and on the Dashboard.
- **Review gate.** Scenario files and the generated persona prompts start unapproved, exactly like the other content, and need my approval.
- *Verify:* a full simulation by voice and by text; goals tracking; the report; tests for the scenario schema, the goal tracking, the seat cap and no key or prompt leakage.

### M27: Tests, documentation and hardening
- Update and extend the Playwright suite: entry selector (disabled options), every nav item, a Simulation end to end (fake providers), the unified History, redirects for old hash links, mobile viewport, reduced motion, dark mode, and an Axe check on every page.
- Add tests for profile loading, the "second dummy profile" proof, content selection logic and the duplicate checker.
- Write `docs/phase3.md` in the same structure as `docs/phase2.md`: what changed, the milestone table, the new modules, the API and data model changes, the profile and catalog format, how to add a new exam profile, the content status counts, the test results and all `VERIFY:` items. Do not mention the meaning of the product name.
- Final hygiene: no leftover references to the old name outside the historical docs, no stale README text, no unused code.

## 4. Configuration additions (add to `.env.example` with comments)

```
DEFAULT_PROFILE_ID=de-goethe-a2
PROFILES_DIR=./backend/content/profiles
CATALOG_PATH=./backend/content/catalog.json
CONTENT_DAILY_REQUEST_BUDGET=300
CONTENT_TARGET_SETS_LESEN=10
CONTENT_TARGET_SETS_HOEREN=10
CONTENT_TARGET_SETS_SCHREIBEN=10
SIM_MAX_LEARNER_TURNS=14
SIM_HINTS_ENABLED=true
```

## 5. What not to do

- No deployment work, Docker, tunnels or ffmpeg.
- No accounts, passwords, authentication changes or community features beyond the placeholder page.
- Do not implement any exam other than German Goethe A2. Other catalog entries are display-only.
- Do not approve content. Do not explain the product name anywhere. Do not copy any website's assets or branding.
- Do not remove or weaken any existing feature, test, disclaimer or privacy protection.

## 6. After each milestone, reply with

1. What you built (3 lines).
2. Files changed, moved or renamed.
3. Exact commands to verify.
4. Test results (counts, anything skipped).
5. Anything unverified, marked `VERIFY:`.
6. Risks or questions for me.
