#!/usr/bin/env python3
"""
Run pytest with a scope: questions processor, evaluator, both, or full suite.

Usage (from repo root):
  py bin/test.py
  py bin/test.py 1
  py bin/test.py both
  python3 bin/test.py 4
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path


def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def normalize_choice(raw: str | None) -> str:
    if not raw or not str(raw).strip():
        return ""
    s = re.sub(r"\s+", "", str(raw).strip().lower())
    if s in ("1", "1p", "q", "qp", "questions", "questions_processor", "question"):
        return "1"
    if s in ("2", "2e", "e", "eval", "evaluator", "evaluation"):
        return "2"
    if s in ("3", "b", "both", "allagents", "agents"):
        return "3"
    if s in ("4", "a", "all", "full", "everything", "suite"):
        return "4"
    return ""


def pytest_command() -> list[str]:
    if shutil.which("poetry"):
        print("(using: poetry run pytest)", file=sys.stderr)
        return ["poetry", "run", "pytest", "-v"]
    if shutil.which("py"):
        print("(using: py -3 -m pytest)", file=sys.stderr)
        return ["py", "-3", "-m", "pytest", "-v"]
    if shutil.which("python3"):
        print("(using: python3 -m pytest)", file=sys.stderr)
        return ["python3", "-m", "pytest", "-v"]
    if shutil.which("python"):
        print("(using: python -m pytest)", file=sys.stderr)
        return ["python", "-m", "pytest", "-v"]
    print(
        "Could not find poetry, py, python3, or python on PATH.\n"
        "Install Poetry (https://python-poetry.org/docs/#installation) or Python and run:\n"
        "  py -m pip install -e . pytest httpx pytest-mock",
        file=sys.stderr,
    )
    sys.exit(1)


def run_pytest(base: list[str], extra: list[str]) -> int:
    cmd = base + extra
    r = subprocess.run(cmd, cwd=repo_root())
    return r.returncode


def main() -> int:
    os.chdir(repo_root())

    choice = normalize_choice(sys.argv[1] if len(sys.argv) > 1 else None)

    if not choice:
        print()
        print("Choose what to test:")
        print("  [1] Questions processor agent")
        print("  [2] Evaluator agent")
        print("  [3] Both agents (1 + 2)")
        print("  [4] Full test suite (health, connections, utilities, …)")
        print()
        reply = input("Enter choice [1-4] (default: 4): ").strip() or "4"
        choice = normalize_choice(reply) or "4"

    print()
    base = pytest_command()

    if choice == "1":
        print("Running tests: questions processor agent (-m questions_processor)")
        return run_pytest(base, ["-m", "questions_processor"])
    if choice == "2":
        print("Running tests: evaluator agent (-m evaluator)")
        return run_pytest(base, ["-m", "evaluator"])
    if choice == "3":
        print('Running tests: both agents (-m "questions_processor or evaluator")')
        return run_pytest(base, ["-m", "questions_processor or evaluator"])
    if choice == "4":
        print("Running full test suite (tests/)")
        return run_pytest(base, [])

    print(f"Unknown choice: {sys.argv[1]!r}", file=sys.stderr)
    print("Use 1, 2, 3, 4 or questions_processor / evaluator / both / all", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
