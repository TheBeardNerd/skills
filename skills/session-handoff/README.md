# session-handoff

Agent skill for creating and resuming project-local session handoffs. Lets a fresh agent pick up exactly where the last one left off.

## Install

```bash
npx skills add https://github.com/TheBeardNerd/skills --skill session-handoff
```

For non-interactive usage:

```bash
npx skills add https://github.com/TheBeardNerd/skills --skill session-handoff -y
```

## Usage

Once installed, trigger the skill with natural language:

| Intent | Example prompt |
|--------|---------------|
| Save current progress | `"Create a session handoff for this work"` |
| Save with a label | `"Save state as auth-refactor"` |
| Resume later | `"Resume from the last handoff"` |
| Resume a specific one | `"Load the auth-refactor handoff"` |

The agent will also proactively suggest creating a handoff after substantial work (debugging sessions, architecture decisions, large refactors).

## How It Works

### Creating a Handoff

The agent runs `create_handoff.py <slug> [--purpose "..."]`, which scaffolds a timestamped markdown file at `.ai/handoffs/<timestamp>-<slug>.md` inside your project. The agent then fills in all required sections and validates the document before reporting back.

Handoffs are kept out of git by default: when `create_handoff.py` first creates `.ai/handoffs/`, it adds a `.gitignore` there containing `*`. Your project's own `.gitignore` is not touched. To commit handoffs in a project (for example, to resume on another machine), delete `.ai/handoffs/.gitignore`; it is not re-created. Note that a committed handoff adds a commit after the one it records, so `check_staleness.py` will report that one commit as drift.

The agent commits finished work before writing the handoff, asks first if you are on the default branch, and never pushes on its own; it offers to.

Handoff files contain:

| Section | What goes here |
|---------|---------------|
| **Session Metadata** | Timestamp, project path, git branch, commit SHA, working-tree state, next-session focus (auto-captured) |
| **Completed This Session** | What was finished, tested, or merged |
| **Current State Summary** | One-paragraph status snapshot, including uncommitted work in progress |
| **Important Context** | Architecture discoveries, blockers, constraints, environment requirements, user-stated preferences |
| **Unverified Assumptions** | Beliefs not checked this session, with how to confirm each |
| **What Didn't Work** | Failed approaches and why, so the next agent doesn't repeat them |
| **Immediate Next Steps** | Ordered action items for the next agent |
| **Suggested Skills** | Skills the next agent should invoke for the remaining work |
| **How to Verify** | Commands and expected results that prove the current state works |
| **Decisions Made** | Key decisions and their rationale |
| **Critical Files** | Project-relative paths to files that matter |

`validate_handoff.py` checks that all sections are present, no `[TODO:]` placeholders remain, and no secrets were accidentally included. Known token formats (AWS, GitHub, OpenAI/Anthropic, Slack, Google, Stripe, JWTs, private keys, credentials in URLs) fail validation; `password=...`-style assignments produce a warning.

### Resuming a Handoff

The agent runs `list_handoffs.py` (newest first), reads the most relevant handoff completely, then runs `check_staleness.py` to verify the files referenced in **Critical Files** still exist on disk. It works through a resume checklist before taking any action.

`check_staleness.py` flags:
- Missing files referenced in Critical Files
- Git drift: a different branch; HEAD ahead of, behind, or diverged from the handoff's commit; or that commit no longer exists (informational; does not affect the exit code)
- Absolute paths (blocked by default; use `--allow-absolute-paths` to opt in)
- Add `--fail-on-stale` to make CI/automation gates strict

## Package Layout

```text
session-handoff/
├── SKILL.md
├── scripts/
│   ├── create_handoff.py       # scaffold timestamped handoff file
│   ├── list_handoffs.py        # list handoffs newest-first
│   ├── validate_handoff.py     # check completeness + no secrets
│   └── check_staleness.py      # verify Critical Files still exist
├── references/
│   └── resume-checklist.md     # checklist the agent runs before acting
├── templates/
│   └── handoff-template.md     # handoff document template
├── tests/
│   └── test_handoff_scripts.py
└── evals/
    ├── pressure-scenarios.md
    ├── baseline-without-skill.md
    └── green-with-skill.md
```

## Running the Tests

```bash
python3 -m unittest tests/test_handoff_scripts.py
```
