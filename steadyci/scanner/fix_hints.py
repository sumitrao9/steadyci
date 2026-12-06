"""Fix hints: actionable SHA suggestions and remediation snippets (activation loop)."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .actions import parse_uses
from .finding import Finding

# A GitHub Actions `uses:` pin must be a full 40-char lowercase commit SHA.
_SHA_RE = re.compile(r"^[0-9a-f]{40}$")


@dataclass
class FixHint:
    rule_id: str
    title: str
    snippet: str  # suggested YAML/patch fragment

    def to_dict(self) -> dict:
        return {"rule_id": self.rule_id, "title": self.title, "snippet": self.snippet}


# Known latest major SHAs (stable, verified at time of writing; update via Dependabot/Renovate)
# Latest-major commit SHAs, resolved from the GitHub tags API (annotated tags
# dereferenced to commits) and recorded with the tag they correspond to.
# Only 40-hex commit SHAs belong here: suggesting anything else breaks the
# consumer workflow. Re-verify with `steadyci refresh-registry` or Dependabot.
KNOWN_SHAS = {
    "actions/checkout": "11d5960a326750d5838078e36cf38b85af677262",  # v4
    "actions/setup-python": "a26af69be951a213d495a4c3e4e4022e16d87065",  # v5
    "actions/setup-node": "49933ea5288caeca8642d1e84afbd3f7d6820020",  # v4
    "actions/setup-java": "cf277c60eb25467037889841efdb72551f06f6c3",  # v4
    "actions/upload-artifact": "ea165f8d65b6e75b540449e92b4886f43607fa02",  # v4
    "actions/download-artifact": "d3f86a106a0bac45b974a628896c90dbdf5c8093",  # v4
    "actions/cache": "0057852bfaa89a56745cba8c7296529d2fc39830",  # v4
    "actions/github-script": "f28e40c7f34bde8b3046d885e986cb6290c5673b",  # v7
    "actions/labeler": "8558fd74291d67161a8a78ce36a881fa63b766a9",  # v5
    "actions/first-interaction": "2d4393e6bc0e2efb2e48fba7e06819c3bf61ffc9",  # v2
    "github/codeql-action": "74c1aea9df7c0f02e9b7bfe4a8935abf2e5e3aa6",  # v3
}


def _sha_suggestion(action: str) -> str | None:
    """Suggest a verified SHA pin for a bare `owner/repo` or a full `uses:` value.

    SEC010 findings carry the bare `owner/repo` (see rules.py), so accepting only
    `uses:` strings would silently disable every pin hint.
    """
    key = action
    if "@" in action:
        ref = parse_uses(action)
        if not ref or ref.is_sha:
            return None
        key = f"{ref.owner}/{ref.repo}"
    elif "/" not in action:
        return None
    sha = KNOWN_SHAS.get(key)
    # Never emit an unverified pin: a malformed SHA breaks the consumer's CI.
    if sha and _SHA_RE.match(sha):
        return f"{key}@{sha}"
    return None


def hint_for(finding: Finding) -> FixHint | None:
    if finding.rule_id == "SEC010" and finding.action:
        s = _sha_suggestion(finding.action)
        if s:
            return FixHint(
                rule_id="SEC010",
                title=f"Pin {finding.action} to a commit SHA",
                snippet=f"uses: {s}  # pinned by SteadyCI",
            )
    if finding.rule_id == "SEC002":
        return FixHint(
            rule_id="SEC002",
            title="Set least-privilege permissions",
            snippet="permissions:\n  contents: read",
        )
    if finding.rule_id == "REL001":
        return FixHint(
            rule_id="REL001",
            title="Migrate to a supported runner",
            snippet="runs-on: ubuntu-24.04",
        )
    return None


def hints_for(findings) -> list[FixHint]:
    seen = set()
    out = []
    for f in findings:
        h = hint_for(f)
        if h:
            key = (h.rule_id, h.title)
            if key not in seen:
                seen.add(key)
                out.append(h)
    return out
