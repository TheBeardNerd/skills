# clarify — companion hook

`clarify-rule.md` is the lightweight rule injected on every prompt by a
`UserPromptSubmit` hook. The hook prints this file to stdout; Claude Code adds
the text to the prompt context, where it tells the agent to invoke the `clarify`
skill **only** when a prompt is genuinely ambiguous (high bar — see the skill).

## Wiring (global, all projects)

Add to `~/.claude/settings.json` under `hooks`:

```json
"UserPromptSubmit": [
  {
    "hooks": [
      {
        "type": "command",
        "command": "cat ~/.claude/skills/clarify/hook/clarify-rule.md"
      }
    ]
  }
]
```

That path matches a global install
(`npx skills add https://github.com/TheBeardNerd/skills --skill clarify -g -a claude-code`).
For a project install, point it at `.claude/skills/clarify/hook/clarify-rule.md`
(or `.agents/skills/clarify/hook/clarify-rule.md` if you installed without `-a`), or at
this file in a local clone.

The rule is intentionally short — it runs on *every* prompt, so keep its token
cost minimal. Edit `clarify-rule.md` to tune the trigger sensitivity; no settings
change needed.
