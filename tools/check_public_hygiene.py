#!/usr/bin/env python3
"""Deterministic public-repository hygiene gate for block/thou.

Checks repository text files for:
1. Invisible / Trojan-Source Unicode characters (zero-width spaces, bidi
   overrides/isolates, BOMs, and Unicode tag-block characters outside flags).
2. Personal filesystem home paths (allowing only synthetic placeholder names).
3. Secret and private-key markers.

Standard library only; Python 3.9+.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path
from typing import Iterable, List, NamedTuple, Optional, Pattern, Set, Tuple

SKIP_DIRS: Set[str] = {
    ".git",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".venv",
    "venv",
    "node_modules",
}

SKIP_FILES: Set[str] = {
    ".git",  # Git worktree pointer file
}

# Only excluded when scanning the repository root itself.
SELF_EXCLUDED_RELPATHS: Set[str] = {
    "tools/check_public_hygiene.py",
    "tools/test_public_hygiene.py",
}

# Placeholder account names used in synthetic examples and tests.
ALLOWED_HOME_ACCOUNTS: Set[str] = {
    "me",
    "example",
    "person",
    "user",
    "alice",
    "bob",
}

# Invisible / Trojan-Source code points (excluding U+200C/U+200D script/emoji joiners).
INVISIBLE_CODEPOINTS: Set[int] = (
    {0x200B, 0x2060, 0xFEFF}
    | set(range(0x202A, 0x202F))
    | set(range(0x2066, 0x206A))
)

# Unicode Tag block (U+E0001..U+E007F), commonly abused for invisible prompt payloads.
TAG_CHAR_RE: Pattern[str] = re.compile(r"[\U000E0001-\U000E007F]")

HOME_PATH_RE: Pattern[str] = re.compile(
    r"(?<![A-Za-z0-9_])(?:/Users/|/home/|C:\\Users\\)([A-Za-z0-9._-]+)(?:[/\\]|(?![A-Za-z0-9._-]))"
)

SECRET_PATTERNS: Tuple[Tuple[str, Pattern[str]], ...] = (
    ("secret-marker", re.compile(r"\bghp_[A-Za-z0-9]{20,}\b")),
    ("secret-marker", re.compile(r"\bgho_[A-Za-z0-9]{20,}\b")),
    ("secret-marker", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("secret-marker", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{16,}\b")),
    ("secret-marker", re.compile(r"\bsk-proj-[A-Za-z0-9_-]{16,}\b")),
    ("secret-marker", re.compile(r"\bAIzaSy[A-Za-z0-9_-]{20,}\b")),
    ("secret-marker", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("secret-marker", re.compile(r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----")),
)


class Finding(NamedTuple):
    rule: str
    path: str
    line: int
    excerpt: str


def iter_files(root: Path, exclude_self: bool) -> Iterable[Tuple[Path, str]]:
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            if name in SKIP_FILES:
                continue
            full = Path(dirpath) / name
            if full.is_symlink():
                continue
            rel = full.relative_to(root).as_posix()
            if exclude_self and rel in SELF_EXCLUDED_RELPATHS:
                continue
            yield full, rel


def read_text_if_utf8(path: Path) -> Optional[str]:
    try:
        raw = path.read_bytes()
    except OSError:
        return None
    if b"\x00" in raw:
        return None
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return None


def scan_text(rel: str, text: str) -> List[Finding]:
    findings: List[Finding] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        bad_cps = sorted({ord(ch) for ch in line if ord(ch) in INVISIBLE_CODEPOINTS})
        if bad_cps:
            formatted = ", ".join(f"U+{cp:04X}" for cp in bad_cps)
            findings.append(
                Finding(
                    "invisible-unicode",
                    rel,
                    lineno,
                    f"disallowed invisible or bidirectional control character(s): {formatted}",
                )
            )
        if TAG_CHAR_RE.search(line):
            findings.append(
                Finding(
                    "invisible-unicode",
                    rel,
                    lineno,
                    "disallowed Unicode tag-block character(s) (U+E0001..U+E007F)",
                )
            )

        for match in HOME_PATH_RE.finditer(line):
            account = match.group(1)
            if account.lower() not in ALLOWED_HOME_ACCOUNTS:
                findings.append(
                    Finding(
                        "personal-home-path",
                        rel,
                        lineno,
                        f"disallowed home directory path for account '{account}'",
                    )
                )

        for rule, pattern in SECRET_PATTERNS:
            if pattern.search(line):
                findings.append(
                    Finding(rule, rel, lineno, "[redacted secret-like marker]")
                )

    return findings


def scan_tree(root: Path, exclude_self: bool = True) -> Tuple[int, int, List[Finding]]:
    scanned = 0
    skipped = 0
    findings: List[Finding] = []
    for path, rel in iter_files(root, exclude_self=exclude_self):
        text = read_text_if_utf8(path)
        if text is None:
            skipped += 1
            continue
        scanned += 1
        findings.extend(scan_text(rel, text))
    return scanned, skipped, findings


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check repository files for public hygiene and invisible-character issues."
    )
    parser.add_argument(
        "root",
        nargs="?",
        default=str(Path(__file__).resolve().parent.parent),
        help="Directory to scan (defaults to repository root).",
    )
    parser.add_argument(
        "--no-exclude-self",
        action="store_true",
        help="Do not skip tools/check_public_hygiene.py and tools/test_public_hygiene.py.",
    )
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"ERROR: not a directory: {root}", file=sys.stderr)
        return 2

    repo_root = Path(__file__).resolve().parent.parent.resolve()
    exclude_self = (not args.no_exclude_self) and (root == repo_root)
    scanned, skipped, findings = scan_tree(root, exclude_self=exclude_self)

    if findings:
        for finding in findings:
            print(f"HYGIENE {finding.rule} {finding.path}:{finding.line}: {finding.excerpt}")
        print(
            f"public-hygiene: FAILED ({len(findings)} finding(s) across {scanned} file(s), "
            f"{skipped} binary/non-UTF-8 skipped)"
        )
        return 1

    print(f"public-hygiene: OK ({scanned} file(s) scanned, {skipped} binary/non-UTF-8 skipped)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
