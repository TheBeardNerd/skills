#!/usr/bin/env python3
from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import Path


ANY_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+.+$")
CRITICAL_FILES_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+Critical Files\s*$", re.IGNORECASE)
FILE_BULLET = re.compile(r"^\s*[-*]\s+`([^`]+)`(?:\s*:.*)?$")
METADATA_COMMIT = re.compile(r"^\s*-\s+Commit:\s*([0-9a-f]{4,40})\s*$", re.MULTILINE)
METADATA_BRANCH = re.compile(r"^\s*-\s+Branch:\s*(\S+)\s*$", re.MULTILINE)


def run_git(project: Path, *args: str) -> str | None:
    try:
        result = subprocess.run(
            ["git", *args], cwd=project, text=True, capture_output=True, check=False
        )
    except FileNotFoundError:
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def report_git_drift(text: str, project: Path) -> None:
    """Print how far the repo has moved since the handoff. Informational only."""
    commit_match = METADATA_COMMIT.search(text)
    if not commit_match or run_git(project, "rev-parse", "--git-dir") is None:
        return

    handoff_commit = commit_match.group(1)
    branch_match = METADATA_BRANCH.search(text)
    current_branch = run_git(project, "rev-parse", "--abbrev-ref", "HEAD")
    if branch_match and current_branch and branch_match.group(1) != current_branch:
        print(f"DRIFT: on branch {current_branch}, handoff was written on {branch_match.group(1)}")

    if run_git(project, "cat-file", "-e", f"{handoff_commit}^{{commit}}") is None:
        print(f"DRIFT: handoff commit {handoff_commit} not found (rebased, or a different clone?)")
        return

    head_sha = run_git(project, "rev-parse", "HEAD")
    handoff_sha = run_git(project, "rev-parse", f"{handoff_commit}^{{commit}}")
    if head_sha and head_sha == handoff_sha:
        print(f"GIT: HEAD matches handoff commit {handoff_commit}")
        return

    counts = run_git(project, "rev-list", "--left-right", "--count", f"{handoff_commit}...HEAD")
    if not counts:
        return
    behind, ahead = (int(n) for n in counts.split())
    if ahead and behind:
        print(
            f"DRIFT: history diverged from handoff commit {handoff_commit} "
            f"({ahead} new, {behind} missing); compare `git log {handoff_commit}...HEAD` before trusting its state"
        )
    elif ahead:
        print(f"DRIFT: {ahead} commit(s) since handoff; review `git log {handoff_commit}..HEAD` before trusting its state")
    elif behind:
        print(
            f"DRIFT: HEAD is {behind} commit(s) behind handoff commit {handoff_commit}; "
            "pull or check out the handoff's branch before continuing"
        )


def extract_critical_file_refs(text: str) -> list[str]:
    refs: list[str] = []
    in_critical_files = False

    for line in text.splitlines():
        if CRITICAL_FILES_HEADING.match(line):
            in_critical_files = True
            continue

        if ANY_HEADING.match(line):
            in_critical_files = False
            continue

        if not in_critical_files:
            continue

        match = FILE_BULLET.match(line)
        if match:
            refs.append(match.group(1))

    return refs


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fail-on-stale", action="store_true")
    parser.add_argument(
        "--allow-absolute-paths",
        action="store_true",
        help="Allow checking absolute paths from handoff files",
    )
    parser.add_argument("handoff_file")
    args = parser.parse_args()

    handoff = Path(args.handoff_file).resolve()
    project = Path.cwd()
    try:
        text = handoff.read_text()
    except Exception as e:
        print(f"FAIL: Cannot read file: {e}")
        return 1

    report_git_drift(text, project)

    missing: list[str] = []
    blocked_absolute: list[str] = []

    for item in extract_critical_file_refs(text):
        reference = Path(item)

        if reference.is_absolute() and not args.allow_absolute_paths:
            blocked_absolute.append(item)
            continue

        candidate = reference if reference.is_absolute() else (project / reference)
        if not candidate.exists():
            missing.append(item)

    if blocked_absolute:
        print("BLOCKED: absolute path references are disabled by default")
        for item in blocked_absolute:
            print(f"- {item}")
        print("Re-run with --allow-absolute-paths to opt in.")
        return 1

    if missing:
        print("STALE: missing referenced files")
        for item in missing:
            print(f"- {item}")
        return 1 if args.fail_on_stale else 0

    print("FRESH: no missing referenced files detected")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
