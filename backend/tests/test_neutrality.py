"""Pytest wrapper ensuring scripts/check_neutral.py passes in the normal test run."""

import pathlib
import subprocess
import sys


def test_repository_neutrality_guard() -> None:
    repo_root = pathlib.Path(__file__).resolve().parents[2]
    script = repo_root / "scripts" / "check_neutral.py"
    result = subprocess.run(
        [sys.executable, str(script)],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, f"{result.stdout}\n{result.stderr}"
