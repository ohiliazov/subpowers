# Default guards

Applied in every repo after the contract's own `## Guards`, which can override one with an `allow` bullet. The archive
guards are off when the contract's `## Plans` says `dir: none`. For `Edit`, `Write` and `NotebookEdit` a pattern sees
`{"path": "<file>", "added": "<new text>"}`, never the text being replaced.

- deny `Bash` `git push\b[^"|;&]*\s(-f|--force\S*)\b` — Never force-push: it rewrites history others may have pulled.
- deny `Bash` `git\s+(reset\s+--hard|clean\s+-\w*f|checkout\s+--\s+\.(\s|"|$)|restore\s+\.(\s|"|$))` — Whole-repo destructive git commands are forbidden; act on named paths and keep the user's uncommitted work.
- ask `Bash` `\b(pip3? install|uv (add|pip install|tool install)|npm (i|install|add)\s+(-\S+\s+)*[^-\s]\S*|pnpm add|yarn add|bun add|brew install|cargo install|go install|gem install|playwright install|(claude|agy) (plugin|mcp) (install|add))\b` — Nothing is installed without the user's approval.
- ask `Read|Grep` `["/]\.env(\.(?!(example|sample|template)")[^"/]+)?"` — A secret never reaches the transcript: the process that uses it reads `.env` itself and prints only derived results.
- ask `Bash` `\b(cat|less|more|head|tail|bat|grep|rg|awk|sed|strings|xxd)\b[^|;&]*[\s"'=/]\.env(\.(?!(example|sample|template)\b)[\w.-]+)?(?=[\s"'|;&)\\]|$)` — A secret never reaches the transcript: the process that uses it reads `.env` itself and prints only derived results.
- ask `Read|Grep|Glob` `docs/subpowers/plans/archive` — The plan archive opens only when the user asks about archived work.
- ask `Bash` `\b(cat|less|more|head|tail|sed|awk|grep|rg|ugrep|bat|ls|find|wc)\b[^|;&]*[\s"'=/]docs/subpowers/plans/archive` — The plan archive opens only when the user asks about archived work; moving a finished plan into it and excluding it from a search need no prompt.
- ask `Edit|Write|NotebookEdit` `"path": "[^"]*\.(?!(md|mdx|txt|rst)")\w+", "added": ".*(\bTODO\b|\bFIXME\b|\bXXX\b|\bNotImplementedError\b|type:\s*ignore|\bnoqa\b|eslint-disable|@ts-(ignore|nocheck)|\bpytest\.mark\.(skip|xfail)\b|\b(it|describe|test)\.skip\()` — A shortcut marker (TODO, a suppressed check, a skipped test) ships only when the user's own message asks for it; see the core rule on production grade.
