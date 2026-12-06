"""Fix-hint integrity tests.

SteadyCI emits `uses: owner/repo@<sha>` fixes that users paste into their
workflows. A malformed or fabricated SHA breaks the consumer's CI, so every
suggestion must be a real 40-hex commit SHA.
"""

import re
import unittest

from steadyci.scanner.finding import Category, Finding, Severity
from steadyci.scanner.fix_hints import KNOWN_SHAS, hint_for, hints_for
from steadyci.scanner.model import parse_workflow_text
from steadyci.scanner.rules import check_workflow

SHA = re.compile(r"^[0-9a-f]{40}$")


class TestFixHintIntegrity(unittest.TestCase):
    def test_every_known_sha_is_a_full_commit_sha(self):
        for repo, sha in KNOWN_SHAS.items():
            with self.subTest(repo=repo):
                self.assertRegex(sha, SHA, f"{repo} has a non-commit SHA: {sha!r}")

    def test_known_shas_are_unique_per_repo(self):
        self.assertEqual(len(KNOWN_SHAS), len(set(KNOWN_SHAS)))

    def test_sec010_hint_uses_verified_sha(self):
        f = Finding(
            "SEC010",
            Severity.ERROR,
            Category.SECURITY,
            "Action `actions/checkout@v4` is not pinned to a commit SHA",
            action="actions/checkout",
        )
        hint = hint_for(f)
        self.assertIsNotNone(hint)
        assert hint is not None
        self.assertIn(f"@{KNOWN_SHAS['actions/checkout']}", hint.snippet)
        self.assertRegex(hint.snippet.split("@")[1].split()[0], SHA)

    def test_sec010_hint_fires_end_to_end(self):
        """Regression: SEC010 reports a bare owner/repo, so the hint must too."""
        yml = """
name: CI
on: [push]
permissions:
  contents: read
jobs:
  build:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
"""
        wf = parse_workflow_text(yml, "ci.yml")
        findings = check_workflow(wf)
        self.assertTrue(any(f.rule_id == "SEC010" for f in findings))
        hints = hints_for(findings)
        self.assertTrue(hints, "SEC010 produced no fix hint")
        self.assertIn(KNOWN_SHAS["actions/checkout"], hints[0].snippet)

    def test_unknown_action_yields_no_hint(self):
        f = Finding(
            "SEC010",
            Severity.ERROR,
            Category.SECURITY,
            "unpinned",
            action="someorg/unknown-action",
        )
        self.assertIsNone(hint_for(f))

    def test_already_pinned_action_yields_no_hint(self):
        f = Finding(
            "SEC010",
            Severity.ERROR,
            Category.SECURITY,
            "unpinned",
            action=f"actions/checkout@{KNOWN_SHAS['actions/checkout']}",
        )
        # `hint_for` receives the bare action repo from rules.py; a value that
        # somehow carries a ref must not produce a second pin.
        self.assertIsNone(hint_for(f))


if __name__ == "__main__":
    unittest.main()
