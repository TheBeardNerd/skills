import re
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path


SKILL_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = SKILL_ROOT / "scripts"


COMPLETE_HANDOFF = textwrap.dedent(
    """\
                    # Handoff

                    ## Completed This Session
                    - Reviewed the skill.

                    ## Current State Summary
                    Ready to resume.

                    ## Important Context
                    Uses project-local handoffs.

                    ## Unverified Assumptions
                    - None.

                    ## What Didn't Work
                    - None attempted.

                    ## Immediate Next Steps
                    1. Run the tests.

                    ## Suggested Skills
                    - None.

                    ## How to Verify
                    - `python3 -m unittest` passes.

                    ## Decisions Made
                    - Store files in `.ai/handoffs/`.

                    ## Critical Files
                    - `README.md`: overview
                    """
)


def git(project: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-c", "user.email=t@example.com", "-c", "user.name=Test", *args],
        cwd=project,
        text=True,
        capture_output=True,
        check=True,
    ).stdout.strip()


def init_repo(project: Path) -> str:
    git(project, "init", "-q", "-b", "main")
    git(project, "commit", "-q", "--allow-empty", "-m", "init")
    return git(project, "rev-parse", "--short", "HEAD")


def run_script(name: str, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["python3", str(SCRIPTS_DIR / name), *args],
        cwd=cwd,
        text=True,
        capture_output=True,
        check=False,
    )


class SessionHandoffScriptTests(unittest.TestCase):
    def test_create_handoff_creates_ai_handoffs_and_markdown_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            result = run_script("create_handoff.py", "auth-fix", cwd=project)
            self.assertEqual(result.returncode, 0, result.stderr)
            handoff_dir = project / ".ai" / "handoffs"
            files = list(handoff_dir.glob("*.md"))
            self.assertEqual(len(files), 1)
            self.assertIn("Current State Summary", files[0].read_text())

    def test_list_handoffs_sorts_newest_first(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            handoff_dir = project / ".ai" / "handoffs"
            handoff_dir.mkdir(parents=True)
            older = handoff_dir / "2026-04-20-090000-old.md"
            newer = handoff_dir / "2026-04-21-090000-new.md"
            older.write_text("# old\n")
            newer.write_text("# new\n")
            result = run_script("list_handoffs.py", cwd=project)
            self.assertEqual(result.returncode, 0, result.stderr)
            lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
            self.assertGreaterEqual(len(lines), 2)
            self.assertEqual(lines[:2], [newer.name, older.name])

    def test_validate_handoff_rejects_placeholders(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            handoff = Path(tmp) / "bad.md"
            handoff.write_text("# Handoff\n\n[TODO: fill me]\n")
            result = run_script("validate_handoff.py", str(handoff))
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("placeholder", (result.stdout + result.stderr).lower())

    def test_check_staleness_flags_missing_referenced_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            handoff = project / "sample.md"
            handoff.write_text(
                textwrap.dedent(
                    """\
                    # Handoff

                    ## Critical Files
                    - `src/missing.ts`: important file
                    """
                )
            )
            result = run_script("check_staleness.py", str(handoff), cwd=project)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("STALE", result.stdout)
            self.assertIn("src/missing.ts", result.stdout)

    def test_check_staleness_ignores_backticks_outside_critical_files_section(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            (project / "README.md").write_text("ok\n")
            handoff = project / "sample.md"
            handoff.write_text(
                textwrap.dedent(
                    """\
                    # Handoff

                    ## Current State Summary
                    Run `npm test` before shipping.

                    ## Critical Files
                    - `README.md`: overview
                    """
                )
            )
            result = run_script("check_staleness.py", str(handoff), cwd=project)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("FRESH", result.stdout)
            self.assertNotIn("STALE", result.stdout)

    def test_check_staleness_fail_on_stale_returns_nonzero(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            handoff = project / "sample.md"
            handoff.write_text(
                textwrap.dedent(
                    """\
                    # Handoff

                    ## Critical Files
                    - `src/missing.ts`: important file
                    """
                )
            )
            result = run_script("check_staleness.py", "--fail-on-stale", str(handoff), cwd=project)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("STALE", result.stdout)

    def test_check_staleness_blocks_absolute_paths_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            handoff = project / "sample.md"
            handoff.write_text(
                textwrap.dedent(
                    """\
                    # Handoff

                    ## Critical Files
                    - `/etc/hosts`: system file
                    """
                )
            )
            result = run_script("check_staleness.py", str(handoff), cwd=project)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("BLOCKED", result.stdout)
            self.assertIn("/etc/hosts", result.stdout)

    def test_check_staleness_can_opt_in_to_absolute_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            handoff = project / "sample.md"
            handoff.write_text(
                textwrap.dedent(
                    """\
                    # Handoff

                    ## Critical Files
                    - `/definitely-not-real-xyz`: system file
                    """
                )
            )
            result = run_script("check_staleness.py", "--allow-absolute-paths", str(handoff), cwd=project)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("STALE", result.stdout)
            self.assertIn("/definitely-not-real-xyz", result.stdout)

    def test_validate_handoff_accepts_complete_handoff(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            handoff = Path(tmp) / "good.md"
            handoff.write_text(
                textwrap.dedent(
                    """\
                    # Handoff

                    ## Completed This Session
                    - Reviewed the skill.

                    ## Current State Summary
                    Ready to resume.

                    ## Important Context
                    Uses project-local handoffs.

                    ## Unverified Assumptions
                    - None.

                    ## What Didn't Work
                    - None attempted.

                    ## Immediate Next Steps
                    1. Run the tests.

                    ## Suggested Skills
                    - None.

                    ## How to Verify
                    - `python3 -m unittest` passes.

                    ## Decisions Made
                    - Store files in `.ai/handoffs/`.

                    ## Critical Files
                    - `README.md`: overview
                    """
                )
            )
            result = run_script("validate_handoff.py", str(handoff))
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_validate_handoff_rejects_subheadings_for_required_sections(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            handoff = Path(tmp) / "bad-levels.md"
            handoff.write_text(
                textwrap.dedent(
                    """\
                    # Handoff

                    ### Current State Summary
                    Ready to resume.

                    ### Important Context
                    Uses project-local handoffs.

                    ### Immediate Next Steps
                    1. Run the tests.

                    ### Decisions Made
                    - Store files in `.ai/handoffs/`.

                    ### Critical Files
                    - `README.md`: overview
                    """
                )
            )
            result = run_script("validate_handoff.py", str(handoff))
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Missing required section", result.stdout)

    def test_validate_handoff_rejects_section_name_only_in_body_text(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            handoff = Path(tmp) / "bad-body-text.md"
            handoff.write_text(
                textwrap.dedent(
                    """\
                    # Handoff

                    ## Summary
                    The phrase ## Current State Summary appears here, but not as a real heading.

                    ## Important Context
                    Uses project-local handoffs.

                    ## Immediate Next Steps
                    1. Run the tests.

                    ## Decisions Made
                    - Store files in `.ai/handoffs/`.

                    ## Critical Files
                    - `README.md`: overview
                    """
                )
            )
            result = run_script("validate_handoff.py", str(handoff))
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Missing required section", result.stdout)

    def test_create_handoff_succeeds_without_git(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            result = run_script("create_handoff.py", "nogit", cwd=project)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(".ai/handoffs", result.stdout)
            handoff_text = next((project / ".ai" / "handoffs").glob("*.md")).read_text()
            self.assertIn("- Commit: (no commit)", handoff_text)
            self.assertIn("- Working tree: (no git status)", handoff_text)

    def test_create_handoff_captures_git_commit_and_status(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            subprocess.run(["git", "init", "-q"], cwd=project, check=True)
            subprocess.run(
                ["git", "-c", "user.email=t@example.com", "-c", "user.name=Test", "commit", "-q", "--allow-empty", "-m", "init"],
                cwd=project,
                check=True,
            )
            (project / "untracked.txt").write_text("wip\n")
            result = run_script("create_handoff.py", "gitmeta", cwd=project)
            self.assertEqual(result.returncode, 0, result.stderr)
            handoff_text = next((project / ".ai" / "handoffs").glob("*.md")).read_text()
            commit = subprocess.run(
                ["git", "rev-parse", "--short", "HEAD"],
                cwd=project,
                text=True,
                capture_output=True,
                check=True,
            ).stdout.strip()
            self.assertIn(f"- Commit: {commit}", handoff_text)
            self.assertIn("- Working tree: dirty (1 uncommitted change)", handoff_text)


    def test_template_and_default_template_have_same_sections(self) -> None:
        import importlib.util

        spec = importlib.util.spec_from_file_location("create_handoff", SCRIPTS_DIR / "create_handoff.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        heading = re.compile(r"^## (.+)$", re.MULTILINE)
        template = (SKILL_ROOT / "templates" / "handoff-template.md").read_text()
        self.assertEqual(heading.findall(template), heading.findall(module.DEFAULT_TEMPLATE))
        self.assertIn("Snapshot as of", module.DEFAULT_TEMPLATE)
        self.assertIn("[NEXT_SESSION_FOCUS]", module.DEFAULT_TEMPLATE)

    def test_create_handoff_records_purpose_and_snapshot_banner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            result = run_script("create_handoff.py", "auth", "--purpose", "Ship the [TIMESTAMP] fix", cwd=project)
            self.assertEqual(result.returncode, 0, result.stderr)
            text = next((project / ".ai" / "handoffs").glob("*.md")).read_text()
            # User text is inserted verbatim, not re-expanded as a placeholder.
            self.assertIn("- Next session focus: Ship the [TIMESTAMP] fix", text)
            self.assertRegex(text, r"> Snapshot as of \d{4}-\d{2}-\d{2}-\d{6}\.")
            self.assertIn("## Unverified Assumptions", text)

    def test_create_handoff_without_purpose_marks_focus_unspecified(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            run_script("create_handoff.py", "x", cwd=project)
            text = next((project / ".ai" / "handoffs").glob("*.md")).read_text()
            self.assertIn("- Next session focus: (not specified)", text)

    def test_validate_handoff_requires_unverified_assumptions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            handoff = Path(tmp) / "h.md"
            handoff.write_text(COMPLETE_HANDOFF.replace("## Unverified Assumptions\n- None.\n\n", ""))
            result = run_script("validate_handoff.py", str(handoff))
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Missing required section: ## Unverified Assumptions", result.stdout)

    def test_validate_handoff_rejects_known_token_formats(self) -> None:
        samples = {
            "AWS access key ID": "AKIA" + "A" * 16,
            "GitHub token": "gho_" + "a" * 30,
            "GitHub fine-grained token": "github_pat_" + "a" * 30,
            "OpenAI/Anthropic-style API key": "sk-ant-api03-" + "a" * 30,
            "Slack token": "xoxb-" + "1" * 20,
            "Google API key": "AIza" + "a" * 35,
            "Stripe secret key": "sk_live_" + "a" * 24,
            "JSON Web Token": "eyJ" + "a" * 20 + ".eyJ" + "b" * 20 + "." + "c" * 20,
            "private key block": "-----BEGIN RSA " + "PRIVATE KEY-----",
            "credentials in URL": "postgres://admin:hunter22@db.internal:5432/app",
        }
        for label, secret in samples.items():
            with self.subTest(label=label), tempfile.TemporaryDirectory() as tmp:
                handoff = Path(tmp) / "h.md"
                handoff.write_text(COMPLETE_HANDOFF + f"\nLeaked: {secret}\n")
                result = run_script("validate_handoff.py", str(handoff))
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(f"Found likely secret material ({label})", result.stdout)
                self.assertNotIn(secret, result.stdout)

    def test_validate_handoff_warns_on_secret_assignment_without_failing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            handoff = Path(tmp) / "h.md"
            handoff.write_text(COMPLETE_HANDOFF + "\nSet password=correcthorse in .env\n")
            result = run_script("validate_handoff.py", str(handoff))
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn("WARN:", result.stdout)
            self.assertIn("PASS", result.stdout)

    def test_validate_handoff_does_not_warn_on_redacted_values(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            handoff = Path(tmp) / "h.md"
            handoff.write_text(COMPLETE_HANDOFF + "\napi_key: [REDACTED]\npassword=<from 1Password>\n")
            result = run_script("validate_handoff.py", str(handoff))
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertNotIn("WARN:", result.stdout)

    def test_check_staleness_reports_matching_commit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            sha = init_repo(project)
            handoff = project / "h.md"
            handoff.write_text(f"# H\n\n## Session Metadata\n- Branch: main\n- Commit: {sha}\n")
            result = run_script("check_staleness.py", str(handoff), cwd=project)
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn(f"GIT: HEAD matches handoff commit {sha}", result.stdout)
            self.assertNotIn("DRIFT", result.stdout)

    def test_check_staleness_reports_commits_since_handoff_without_failing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            sha = init_repo(project)
            git(project, "commit", "-q", "--allow-empty", "-m", "two")
            git(project, "commit", "-q", "--allow-empty", "-m", "three")
            handoff = project / "h.md"
            handoff.write_text(f"# H\n\n## Session Metadata\n- Branch: main\n- Commit: {sha}\n")
            result = run_script("check_staleness.py", "--fail-on-stale", str(handoff), cwd=project)
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn("DRIFT: 2 commit(s) since handoff", result.stdout)
            self.assertIn(f"git log {sha}..HEAD", result.stdout)

    def test_create_handoff_keeps_new_handoff_dir_out_of_git(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            init_repo(project)
            result = run_script("create_handoff.py", "ignored", cwd=project)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((project / ".ai" / "handoffs" / ".gitignore").read_text().splitlines()[-1], "*")
            self.assertEqual(git(project, "status", "--porcelain"), "")
            text = Path(result.stdout.strip()).read_text()
            self.assertIn("- Working tree: clean", text)

    def test_create_handoff_does_not_recreate_deleted_gitignore(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            run_script("create_handoff.py", "first", cwd=project)
            gitignore = project / ".ai" / "handoffs" / ".gitignore"
            gitignore.unlink()
            run_script("create_handoff.py", "second", cwd=project)
            self.assertFalse(gitignore.exists())

    def test_create_handoff_leaves_existing_handoff_dir_alone(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            (project / ".ai" / "handoffs").mkdir(parents=True)
            run_script("create_handoff.py", "existing", cwd=project)
            self.assertFalse((project / ".ai" / "handoffs" / ".gitignore").exists())

    def test_check_staleness_reports_head_behind_handoff(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            init_repo(project)
            git(project, "commit", "-q", "--allow-empty", "-m", "two")
            sha = git(project, "rev-parse", "--short", "HEAD")
            git(project, "reset", "-q", "--hard", "HEAD~1")
            handoff = project / "h.md"
            handoff.write_text(f"# H\n\n## Session Metadata\n- Branch: main\n- Commit: {sha}\n")
            result = run_script("check_staleness.py", str(handoff), cwd=project)
            self.assertIn("DRIFT: HEAD is 1 commit(s) behind handoff commit", result.stdout)
            self.assertNotIn("matches", result.stdout)

    def test_check_staleness_reports_diverged_history(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            init_repo(project)
            git(project, "commit", "-q", "--allow-empty", "-m", "handoff-side")
            sha = git(project, "rev-parse", "--short", "HEAD")
            git(project, "reset", "-q", "--hard", "HEAD~1")
            git(project, "commit", "-q", "--allow-empty", "-m", "other-side")
            handoff = project / "h.md"
            handoff.write_text(f"# H\n\n## Session Metadata\n- Branch: main\n- Commit: {sha}\n")
            result = run_script("check_staleness.py", str(handoff), cwd=project)
            self.assertIn("DRIFT: history diverged", result.stdout)
            self.assertIn("(1 new, 1 missing)", result.stdout)

    def test_check_staleness_reports_branch_change_and_missing_commit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            init_repo(project)
            handoff = project / "h.md"
            handoff.write_text("# H\n\n## Session Metadata\n- Branch: feature/x\n- Commit: deadbeef\n")
            result = run_script("check_staleness.py", str(handoff), cwd=project)
            self.assertIn("DRIFT: on branch main, handoff was written on feature/x", result.stdout)
            self.assertIn("DRIFT: handoff commit deadbeef not found", result.stdout)

    def test_check_staleness_skips_git_report_outside_repo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            handoff = project / "h.md"
            handoff.write_text("# H\n\n## Session Metadata\n- Commit: deadbeef\n")
            result = run_script("check_staleness.py", str(handoff), cwd=project)
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertNotIn("DRIFT", result.stdout)
            self.assertNotIn("GIT:", result.stdout)


if __name__ == "__main__":
    unittest.main()
