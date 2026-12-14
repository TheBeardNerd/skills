#!/usr/bin/env python3
from __future__ import annotations

import re
import sys
from pathlib import Path


REQUIRED_SECTIONS = [
    "Completed This Session",
    "Current State Summary",
    "Important Context",
    "Unverified Assumptions",
    "What Didn't Work",
    "Immediate Next Steps",
    "Suggested Skills",
    "How to Verify",
    "Decisions Made",
    "Critical Files",
]
LEVEL2_HEADING = re.compile(r"^\s{0,3}##\s+(.+?)\s*$", re.MULTILINE)
TODO_PLACEHOLDER = re.compile(r"\[TODO:[^\]]*\]", re.IGNORECASE)

# High-confidence token formats: any match fails validation.
SECRET_PATTERNS = [
    ("AWS access key ID", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}")),
    ("GitHub fine-grained token", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}")),
    ("OpenAI/Anthropic-style API key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}")),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}")),
    ("Stripe secret key", re.compile(r"\b[rs]k_live_[0-9A-Za-z]{16,}")),
    ("JSON Web Token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    ("private key block", re.compile(r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----")),
    ("credentials in URL", re.compile(r"\b[a-z][a-z0-9+.-]*://[^\s:/@]+:[^\s:/@]{3,}@", re.IGNORECASE)),
]

# Lower-confidence: a secret-looking name assigned a literal value. Warn only,
# because prose like `api_key: settings.API_KEY` is common and harmless.
SECRET_ASSIGNMENT = re.compile(
    r"\b(?:password|passwd|pwd|secret|api[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret)\b"
    r"[\"']?\s*[:=]\s*[\"']?"
    r"(?![<\[{$*]|REDACTED|redacted)"
    r"[^\s\"'`]{8,}",
    re.IGNORECASE,
)


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: validate_handoff.py <handoff-file>")
        return 2

    path = Path(sys.argv[1])
    try:
        text = path.read_text()
    except Exception as e:
        print(f"FAIL: Cannot read file: {e}")
        return 1

    failures: list[str] = []
    warnings: list[str] = []
    section_headings = {match.group(1).strip() for match in LEVEL2_HEADING.finditer(text)}

    if TODO_PLACEHOLDER.search(text):
        failures.append("Found placeholder text")

    for section in REQUIRED_SECTIONS:
        if section not in section_headings:
            failures.append(f"Missing required section: ## {section}")

    for label, pattern in SECRET_PATTERNS:
        if pattern.search(text):
            failures.append(f"Found likely secret material ({label}); replace it with [REDACTED]")

    for match in SECRET_ASSIGNMENT.finditer(text):
        line_no = text.count("\n", 0, match.start()) + 1
        warnings.append(f"line {line_no}: possible secret assigned to a credential-like name; confirm or replace with [REDACTED]")

    for warning in warnings:
        print(f"WARN: {warning}")

    if failures:
        for failure in failures:
            print(f"FAIL: {failure}")
        return 1

    print("PASS: handoff looks complete")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
