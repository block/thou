#!/usr/bin/env python3
"""Run every repository validation check used in CI.

Standard library only (relies on jsonschema for research/evals/schema/check.py).
Python 3.9+.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import List, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent


def build_steps() -> List[Tuple[str, List[str]]]:
    py = sys.executable
    eval_files = sorted(
        str(p.relative_to(REPO_ROOT))
        for p in REPO_ROOT.glob("research/evals/*/*.json")
        if p.is_file()
    )
    if not eval_files:
        raise RuntimeError("No eval JSON files found under research/evals/*/*.json")

    steps: List[Tuple[str, List[str]]] = [
        (
            "Unit tests and conformance fixtures",
            [py, "-m", "unittest", "discover", "-s", "tools", "-p", "test_*.py"],
        ),
        (
            "Lint the valid-full fixture",
            [py, "tools/thou_lint.py", "protocol/conformance/fixtures/valid-full/store"],
        ),
        (
            "Public repository hygiene",
            [py, "tools/check_public_hygiene.py"],
        ),
        (
            "The thou layer for Claude Code",
            [py, "-m", "unittest", "discover", "-s", "layer/tests", "-p", "test_*.py"],
        ),
        (
            "Check every eval file",
            [py, "research/evals/schema/check.py", "--strict", *eval_files],
        ),
    ]

    scorer_dir = REPO_ROOT / "research" / "sovereignty-benchmark" / "artifact"
    if scorer_dir.is_dir():
        steps.append(
            (
                "The paper's reference scorer",
                [
                    py,
                    "-m",
                    "unittest",
                    "discover",
                    "-s",
                    "research/sovereignty-benchmark/artifact",
                    "-p",
                    "test_*.py",
                ],
            )
        )

    return steps


def main() -> int:
    steps = build_steps()
    failed: List[str] = []

    for label, cmd in steps:
        print(f"==> {label}")
        proc = subprocess.run(cmd, cwd=REPO_ROOT)
        if proc.returncode != 0:
            if label == "Check every eval file" and proc.returncode == 2:
                try:
                    import jsonschema  # noqa: F401
                except ImportError:
                    print(
                        'Hint: install jsonschema first: python3 -m pip install "jsonschema>=4.18,<5"',
                        file=sys.stderr,
                    )
            failed.append(f"{label} (exit {proc.returncode})")

    print()
    if failed:
        print("check_all: FAILED")
        for item in failed:
            print(f"  - {item}")
        return 1

    print(f"check_all: OK ({len(steps)} checks passed)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
