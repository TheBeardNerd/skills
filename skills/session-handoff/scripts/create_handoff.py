#!/usr/bin/env python3
from __future__ import annotations

import argparse
import re
import subprocess
from datetime import datetime
from pathlib import Path


DEFAULT_TEMPLATE = """# Handoff: [TASK_TITLE]\n\n> Snapshot as of [TIMESTAMP]. Every claim below was true when written but may have moved on: check branches, PRs, issues, and the working tree before acting on it.\n\n## Session Metadata\n- Created: [TIMESTAMP]\n- Project: [PROJECT_PATH]\n- Branch: [GIT_BRANCH]\n- Commit: [GIT_COMMIT]\n- Working tree: [GIT_STATUS]\n- Next session focus: [NEXT_SESSION_FOCUS]\n\n## Completed This Session\n- [TODO: what was finished]\n\n## Current State Summary\n[TODO: summarize the current state]\n\n## Important Context\n[TODO: capture the critical context]\n\n## Unverified Assumptions\n- [TODO: unchecked beliefs and how to confirm them, or "None"]\n\n## What Didn't Work\n- [TODO: failed approaches and why, or "None attempted"]\n\n## Immediate Next Steps\n1. [TODO: first next step]\n\n## Suggested Skills\n- [TODO: skills to invoke, or "None"]\n\n## How to Verify\n- [TODO: command and expected result]\n\n## Decisions Made\n- [TODO: key decision]\n\n## Critical Files\n- [TODO: path]: why it matters\n"""


def run_git(project: Path, *args: str) -> str | None:
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=project,
            text=True,
            capture_output=True,
            check=False,
        )
    except FileNotFoundError:
        return None
    if result.returncode == 0:
        return result.stdout.strip()
    return None


def detect_branch(project: Path) -> str:
    return run_git(project, "rev-parse", "--abbrev-ref", "HEAD") or "(no git branch)"


def detect_commit(project: Path) -> str:
    return run_git(project, "rev-parse", "--short", "HEAD") or "(no commit)"


def detect_status(project: Path) -> str:
    status = run_git(project, "status", "--porcelain")
    if status is None:
        return "(no git status)"
    if not status:
        return "clean"
    dirty = [line for line in status.splitlines() if line.strip()]
    return f"dirty ({len(dirty)} uncommitted change{'s' if len(dirty) != 1 else ''})"


def sanitize_slug(slug: str) -> str:
    safe_slug = Path(slug).name
    safe_slug = re.sub(r"[^A-Za-z0-9._-]+", "-", safe_slug)
    safe_slug = safe_slug.strip(".-_")
    return safe_slug or "handoff"


def load_template() -> str:
    template_path = Path(__file__).resolve().parents[1] / "templates" / "handoff-template.md"
    if template_path.exists():
        return template_path.read_text()
    return DEFAULT_TEMPLATE


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("slug")
    parser.add_argument(
        "--purpose",
        default="",
        help="What the next session will focus on; recorded so the handoff can be tailored to it",
    )
    args = parser.parse_args()

    project = Path.cwd()
    handoff_dir = project / ".ai" / "handoffs"
    created_dir = not handoff_dir.exists()
    handoff_dir.mkdir(parents=True, exist_ok=True)
    if created_dir:
        # Keep handoffs out of git by default, without touching the project's own
        # .gitignore. Only written on first creation, so deleting it opts in for good.
        (handoff_dir / ".gitignore").write_text(
            "# Handoffs are local, in-flight notes. Delete this file to commit them.\n*\n"
        )
    slug = sanitize_slug(args.slug)

    timestamp = datetime.now().strftime("%Y-%m-%d-%H%M%S")
    handoff_file = handoff_dir / f"{timestamp}-{slug}.md"
    handoff_text = (
        load_template()
        .replace("[TASK_TITLE]", slug)
        .replace("[TIMESTAMP]", timestamp)
        .replace("[PROJECT_PATH]", str(project))
        .replace("[GIT_BRANCH]", detect_branch(project))
        .replace("[GIT_COMMIT]", detect_commit(project))
        .replace("[GIT_STATUS]", detect_status(project))
        # Last, so user-supplied text is never itself treated as a placeholder.
        .replace("[NEXT_SESSION_FOCUS]", args.purpose.strip() or "(not specified)")
    )
    handoff_file.write_text(handoff_text)
    print(handoff_file)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
