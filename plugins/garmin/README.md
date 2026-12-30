# Garmin Personal API for Codex and Claude Code

Read your own Garmin Connect data and compare training and wellness. Install Garmin independently of the Subpowers workflow. Run the commands for your agent from any directory. No repository checkout, SDK or pip install is needed.

## Codex

```sh
codex plugin marketplace add ohiliazov/subpowers
codex plugin add garmin@subpowers
```

If you already registered this GitHub marketplace, replace the first command with `codex plugin marketplace upgrade subpowers`.

## Claude Code

```sh
claude plugin marketplace add ohiliazov/subpowers
claude plugin install garmin@subpowers
```

If already registered, replace the first command with `claude plugin marketplace update subpowers`.

## First use

Open a new local agent session and ask **“Use the Garmin skill to help me connect Garmin and check data availability without showing measurements.”** In Claude Code you can also invoke `/garmin:garmin`.

1. Create your personal key using [Garmin’s instructions](https://developer.garmin.com/gc-developer-program/personal/personal-api/). Never paste it into chat.
2. Prefer a private secret field scoped to the reader as `GARMIN_PERSONAL_API_KEY` when available. Otherwise the skill gives you a complete command for your own Bash or Zsh terminal. Paste the command, then enter the key at the hidden prompt. It uses the installed plugin and forgets the key when the check exits.
3. Check the counts for daily summaries, sleep, HRV and activities over the last seven completed days. Empty results can mean missing records or a pending device sync. A successful check alone does not grant future agent access.

For continued use, ask the skill for session setup. Run its generated command in a private terminal and launch your trusted local agent there. Any process inheriting that environment can read the key. Existing apps cannot inherit a later change. If the host filters the key, use private terminal reads. After closing the agent run `unset GARMIN_PERSONAL_API_KEY`.

The reader requires local Python 3.10+ and HTTPS access. Phones need a compatible runtime or trusted computer. The key goes to Garmin for token exchange. The built-in reader keeps tokens in memory. Agent results can reach a remote model. Saved FIT files may contain precise locations.

## Examples

- “Check whether my Garmin data is available without showing measurements.”
- “Compare my running distance and duration over the last two 28-day periods.”
- “How does last night's sleep compare with my previous 90 days?”

See [skill instructions](skills/garmin/SKILL.md) and [command reference](skills/garmin/references/commands.md) for report semantics, limits and optional SDK use.
