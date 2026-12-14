# skills

A collection of installable [Agent Skills](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview)
for Claude. Each skill lives in its own directory under `skills/` with a `SKILL.md`,
a README, a `package.json`, and an evals trio, plus whatever supporting files it needs.

## Available skills

| Skill | What it does |
|-------|--------------|
| [skill-builder](skills/skill-builder) | Meta-skill that decides the correct structure for a new skill and builds it — scaffolds, populates, and enforces a hard validation gate before it's done. |
| [agent-builder](skills/agent-builder) | Decides whether a job wants a Claude Code subagent (vs. a skill, hook, or CLAUDE.md) and which topology, then scaffolds a native `.claude/agents/<name>.md` subagent (system prompt, tool permissions, model) plus a design blueprint, behind a hard validation gate. |
| [csv-to-markdown](skills/csv-to-markdown) | Converts CSV data into a GitHub-flavored Markdown table, handling quoted fields, embedded commas/newlines, and pipe characters. |
| [session-handoff](skills/session-handoff) | Creates and resumes project-local session handoffs so a fresh agent can pick up exactly where the last one left off. |
| [clarify](skills/clarify) | Sharpens vague or low-effort prompts before work begins — interviews with structured questions, rewrites the request, confirms, then proceeds. Pairs with a `UserPromptSubmit` hook that triggers it only on genuinely ambiguous prompts. |

## Install

Install any skill straight from this repo:

```bash
npx skills add https://github.com/TheBeardNerd/skills --skill <name>
```

Skills install into the current project by default; add `-g` to install globally, or
`-y` for a non-interactive install. Run with `--list` to see every skill in the repo.
For example:

```bash
npx skills add https://github.com/TheBeardNerd/skills --skill skill-builder
```

## Repository layout

```
skills/
  <name>/
    SKILL.md          # frontmatter (name, description) + operating procedure
    README.md         # install + usage
    package.json      # @twc/<name>-skill
    .gitignore
    evals/            # baseline / green / pressure trio
    references/       # optional: on-demand depth (progressive disclosure)
    scripts/          # optional: stdlib-only Python helpers
    templates/        # optional: artifact skeletons
    tests/            # optional: unittest for the scripts
    hook/             # optional: companion Claude Code hook (clarify)
```

## Develop

Skill scripts are Python 3 (stdlib only). Skills that ship scripts have `unittest`
tests:

```bash
cd skills/<name> && python3 -m unittest discover -s tests
```

New skills are built with **skill-builder**, which validates every skill against a
hard gate: parseable frontmatter, a kebab-case `name` matching the directory, a
trigger-quality description, SKILL.md at most 500 lines, `README.md`/`package.json`/`.gitignore`
present, scripts that compile, relative links that resolve, and a secret scan:

```bash
python3 skills/skill-builder/scripts/validate_skill.py skills/<name>
```

## License

[MIT](LICENSE)
