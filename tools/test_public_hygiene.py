#!/usr/bin/env python3
"""Unit tests for tools/check_public_hygiene.py."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from check_public_hygiene import main as hygiene_main
from check_public_hygiene import scan_text, scan_tree

REPO_ROOT = Path(__file__).resolve().parent.parent


class PublicHygieneTests(unittest.TestCase):
    def test_clean_text_passes(self) -> None:
        text = (
            "Store path: ~/.me\n"
            "Synthetic examples: /Users/me/.me and /Users/Me/.ME and /home/alice/notes\n"
            "Public repo: https://github.com/block/thou\n"
            "Emoji joiner allowed: \u200d\n"
        )
        self.assertEqual(scan_text("docs/example.md", text), [])

    def test_invisible_unicode_fails(self) -> None:
        samples = [
            "hidden\u200bspace",
            "bidi\u202eoverride",
            "isolate\u2066mark",
            "bom\ufeffinside",
            "tag\U000E0041payload",
        ]
        for idx, sample in enumerate(samples, start=1):
            findings = scan_text(f"sample_{idx}.md", sample)
            self.assertEqual(
                [f.rule for f in findings],
                ["invisible-unicode"],
                f"expected invisible-unicode finding for sample {idx}",
            )

    def test_personal_home_paths_fail(self) -> None:
        for sample in (
            "path = '/Users/jdoe/work/file.txt'",
            "path = '/home/jsmith/.config/app'",
            "path = 'C:\\Users\\jdoe\\Documents\\store'",
            "see /Users/jdoe",
            "home is /home/jsmith",
        ):
            findings = scan_text("script.py", sample)
            self.assertEqual([f.rule for f in findings], ["personal-home-path"])

    def test_secret_markers_fail_and_redact(self) -> None:
        fake_gh = "ghp_" + "A" * 24
        fake_ant = "sk-ant-" + "B" * 20
        fake_aws = "AKIA" + "1" * 16
        fake_pem = "-----BEGIN OPENSSH PRIVATE KEY-----"
        for marker in (fake_gh, fake_ant, fake_aws, fake_pem):
            findings = scan_text("leak.txt", f"token={marker}")
            self.assertEqual([f.rule for f in findings], ["secret-marker"])
            self.assertNotIn(marker, findings[0].excerpt)

    def test_binary_and_git_pointer_files_are_skipped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").write_text("gitdir: /Users/jdoe/repo/.git/worktrees/wt\n", encoding="utf-8")
            (root / "image.bin").write_bytes(b"\x89PNG\x00/Users/jdoe/secret")
            (root / "clean.md").write_text("Synthetic fixture only.\n", encoding="utf-8")
            scanned, skipped, findings = scan_tree(root, exclude_self=False)
            self.assertEqual(scanned, 1)
            self.assertEqual(skipped, 1)
            self.assertEqual(findings, [])

    def test_repository_tree_is_clean(self) -> None:
        self.assertEqual(hygiene_main([str(REPO_ROOT)]), 0)


if __name__ == "__main__":
    unittest.main()
