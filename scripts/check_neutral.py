"""Repository neutrality guard (M30).

Fails if exam-, language-, level-, or product-history-specific terms appear
outside the explicit allowlist of profile data, historical docs, migrations,
and M31-tracked compatibility files.

Usage (from repo root):
    backend/.venv/Scripts/python.exe scripts/check_neutral.py
"""

from __future__ import annotations

import pathlib
import re
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]

SKIP_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    ".venv-piper",
    "dist",
    "exports",
    "audio_cache",
    "voices",
    "__pycache__",
    "test-results",
    "playwright-report",
    ".tmp",
    ".pytest_cache",
}

SKIP_EXTS = {
    ".db",
    ".wav",
    ".onnx",
    ".png",
    ".jpg",
    ".webp",
    ".ico",
    ".lock",
    ".pyc",
    ".zip",
    ".wasm",
    ".mjs",
    ".tsbuildinfo",
}

SKIP_FILES = {
    "package-lock.json",
    ".env",
    "scripts/check_neutral.py",
    "backend/tests/test_neutrality.py",
}

# Directory / prefix allowlist: profile data, historical docs, migrations.
ALLOWLIST_PREFIXES = (
    "backend/content/profiles/",
    "backend/content/voices/",
    "backend/app/profiles/",
    "backend/alembic/versions/",
    "docs/phase",
    "docs/MASTER_PROMPT",
    "frontend/e2e/",
)

# Exact allowlisted files: catalog, profile loader, historical docs, and
# M31 compatibility files (to be shrunk as M31 moves exam-specific logic
# behind profile interfaces).
ALLOWLIST_FILES = {
    "backend/content/catalog.json",
    "backend/app/profiles.py",
    "docs/neutrality_audit.md",
    "docs/draft1.md",
    "docs/GEMINI.md",
    ".gitignore",
    ".env.example",
    "frontend/playwright.config.ts",
    # M31 compatibility layer (live API keys, DB columns, existing profile defaults)
    "backend/app/attempts.py",
    "backend/app/config.py",
    "backend/app/content_bank.py",
    "backend/app/content_quality.py",
    "backend/app/db.py",
    "backend/app/exam.py",
    "backend/app/hoeren_audio.py",
    "backend/app/main.py",
    "backend/app/mock_exam.py",
    "backend/app/progress.py",
    "backend/app/prompts.py",
    "backend/app/providers/fakes.py",
    "backend/app/report.py",
    "backend/app/schreiben.py",
    "backend/app/simulations.py",
    "backend/app/tools/check_providers.py",
    "backend/app/tools/content.py",
    "backend/app/voices.py",
    # Profile-specific backend tests & fixtures
    "backend/tests/test_accounts.py",
    "backend/tests/test_cards.py",
    "backend/tests/test_content_lint_and_hardening.py",
    "backend/tests/test_content_pipeline.py",
    "backend/tests/test_content_scaleup.py",
    "backend/tests/test_exam.py",
    "backend/tests/test_hoeren.py",
    "backend/tests/test_lesen.py",
    "backend/tests/test_mock_and_progress.py",
    "backend/tests/test_owner_review.py",
    "backend/tests/test_profiles.py",
    "backend/tests/test_providers.py",
    "backend/tests/test_report_and_db.py",
    "backend/tests/test_schreiben.py",
    "backend/tests/test_simulations.py",
    "backend/tests/test_unified_history.py",
    "backend/tests/test_user_exams_and_scoring.py",
    "backend/tests/test_voices_and_piper.py",
    "backend/tests/test_ws_exam.py",
    # Frontend M31 compatibility files (module route/key types & player filenames)
    "frontend/src/App.tsx",
    "frontend/src/index.css",
    "frontend/src/styles/tokens.css",
    "frontend/src/lib/router.ts",
    "frontend/src/lib/router.test.ts",
    "frontend/src/lib/ws.ts",
    "frontend/src/components/Cards.tsx",
    "frontend/src/components/Dashboard.tsx",
    "frontend/src/components/DesignShowcase.tsx",
    "frontend/src/components/History.tsx",
    "frontend/src/components/HoerenPlayer.tsx",
    "frontend/src/components/LesenPlayer.tsx",
    "frontend/src/components/Lobby.tsx",
    "frontend/src/components/MockExamRunner.tsx",
    "frontend/src/components/MockExamsPage.tsx",
    "frontend/src/components/SchreibenPlayer.tsx",
    "frontend/src/components/SimulationRoom.tsx",
    "frontend/src/components/ui/Primitives.tsx",
}

FORBIDDEN_PATTERN = re.compile(
    r"(goethe|german|deutsch|lesen|hören|hoeren|schreiben|sprechen|telc|sprechpath|speaking[- ]only|\ba2\b|_a2\b|a2_|-a2\b|\blearner\b|\bbeginner\b|\bstudent\b)",
    re.IGNORECASE,
)

# README may mention the first available profile example (`de-goethe-a2`, German, Goethe-Zertifikat A2),
# but must never contain old product names, speaking-only framing, or learner/student/beginner.
README_FORBIDDEN_PATTERN = re.compile(
    r"(sprechpath|speaking[- ]only|\blearner\b|\bbeginner\b|\bstudent\b)",
    re.IGNORECASE,
)


def is_allowlisted(rel_path: str) -> bool:
    if rel_path in SKIP_FILES or rel_path in ALLOWLIST_FILES:
        return True
    return any(rel_path.startswith(prefix) for prefix in ALLOWLIST_PREFIXES)


def scan_repository(root: pathlib.Path = REPO_ROOT) -> list[str]:
    violations: list[str] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.suffix.lower() in SKIP_EXTS:
            continue
        rel = path.relative_to(root).as_posix()
        if rel == "README.md":
            text = path.read_text(encoding="utf-8")
            for lineno, line in enumerate(text.splitlines(), 1):
                for match in README_FORBIDDEN_PATTERN.finditer(line):
                    violations.append(
                        f"{rel}:{lineno}: forbidden term '{match.group(0)}' -> {line.strip()[:120]}"
                    )
            continue
        if is_allowlisted(rel):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            for match in FORBIDDEN_PATTERN.finditer(line):
                violations.append(
                    f"{rel}:{lineno}: forbidden term '{match.group(0)}' -> {line.strip()[:120]}"
                )
    return violations


def main() -> int:
    violations = scan_repository(REPO_ROOT)
    if violations:
        print(f"Neutrality check FAILED ({len(violations)} violation(s)):")
        for item in violations:
            print(f"  {item}")
        return 1
    print("Neutrality check PASSED (0 violations outside allowlist).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
