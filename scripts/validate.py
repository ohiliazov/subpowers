#!/usr/bin/env python3
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "subpowers"
SKILLS = PLUGIN / "skills"
TEMPLATE = PLUGIN / "templates" / "subpowers.md"
DEFAULT_GUARDS = PLUGIN / "hooks" / "guards.md"
GUARD_LINE = re.compile(r"^- (deny|ask|allow) `([^`]+)` `([^`]+)` — .+$")
GITHUB_REPO = re.compile(r"[A-Za-z0-9-]+/[A-Za-z0-9._-]+")

DESTRUCTIVE = ("git reset --hard", "git restore .", "git clean -fd", "git checkout -- .")

errors: list[str] = []
checks = 0


def fail(msg: str) -> None:
    errors.append(msg)


def check(label: str) -> None:
    global checks
    checks += 1
    print(f"  {label}")


def frontmatter(text: str) -> str | None:
    m = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    return m.group(1) if m else None


def headings(text: str) -> list[str]:
    out, fenced = [], False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
        elif not fenced and line.startswith("## "):
            out.append(line[3:].strip())
    return out


def source_error(source: object, root: Path) -> str | None:
    if isinstance(source, str) and source:
        target = (root / source).resolve()
        if not target.is_relative_to(root.resolve()) or not target.is_dir():
            return f"source {source!r} is not a directory in this repo"
        return None
    if isinstance(source, dict) and source.get("source") == "github":
        repo = source.get("repo")
        if not isinstance(repo, str) or not GITHUB_REPO.fullmatch(repo):
            return f"GitHub source needs repo as 'owner/name', got {repo!r}"
        return None
    return f"source must be a local path or a GitHub source, got {source!r}"


def marketplace_errors(entries: list[dict], root: Path) -> list[str]:
    found, seen = [], set()
    for entry in entries:
        name = entry.get("name")
        if not name:
            found.append("a plugin has no name")
        elif name in seen:
            found.append(f"plugin {name!r} is listed twice")
        seen.add(name)
        if error := source_error(entry.get("source"), root):
            found.append(f"plugin {name!r}: {error}")
    return found


def plugin_errors(entries: list[dict], root: Path) -> list[str]:
    found = []
    for entry in entries:
        name, source = entry.get("name"), entry.get("source")
        if not isinstance(source, str) or source_error(source, root):
            continue
        folder = root / source
        try:
            declared = json.loads((folder / ".claude-plugin" / "plugin.json").read_text()).get("name")
        except (OSError, json.JSONDecodeError) as exc:
            found.append(f"plugin {name!r}: unreadable plugin.json: {exc}")
            continue
        if declared != name:
            found.append(f"plugin {name!r}: its plugin.json says {declared!r}")
        found += [
            f"plugin {name!r}: {skill.name} is a separate setup command; set the project up on first use instead"
            for skill in sorted((folder / "skills").glob("*-init"))
        ]
    return found


def main() -> int:
    skill_dirs = sorted(p for p in SKILLS.iterdir() if p.is_dir()) if SKILLS.is_dir() else []
    if not skill_dirs:
        fail(f"no skill directories under {SKILLS.relative_to(ROOT)}")
        print("\n".join(errors))
        return 1
    names = {p.name for p in skill_dirs}
    all_docs = {p: p.read_text() for p in ROOT.rglob("*.md") if ".git" not in p.parts}
    docs = {p: t for p, t in all_docs.items() if ROOT / "plugins" not in p.parents}
    skill_docs = {p: t for p, t in docs.items() if p.name == "SKILL.md"}

    check("manifests: JSON valid, required keys, sources exist")
    mp_path = ROOT / ".claude-plugin" / "marketplace.json"
    pl_path = PLUGIN / ".claude-plugin" / "plugin.json"
    agy_pl_path = PLUGIN / "plugin.json"
    mp = pl = agy_pl = None
    for path in (mp_path, pl_path, agy_pl_path):
        if not path.exists():
            fail(f"{path.relative_to(ROOT)}: missing")
            continue
        try:
            data = json.loads(path.read_text())
        except json.JSONDecodeError as exc:
            fail(f"{path.relative_to(ROOT)}: invalid JSON — {exc}")
            continue
        if path == mp_path:
            mp = data
        elif path == pl_path:
            pl = data
        else:
            agy_pl = data
    if mp is not None:
        for key in ("name", "description", "plugins"):
            if key not in mp:
                fail(f"marketplace.json: missing required key {key!r}")
        for error in marketplace_errors(mp.get("plugins", []), ROOT):
            fail(f"marketplace.json: {error}")
        check("plugins: every plugin in this repo has a matching manifest and no separate setup command")
        for error in plugin_errors(mp.get("plugins", []), ROOT):
            fail(error)
    for label, manifest in (("plugin.json", pl), ("subpowers/plugin.json", agy_pl)):
        if manifest is not None:
            for key in ("name", "description", "version"):
                if key not in manifest:
                    fail(f"{label}: missing required key {key!r}")

    check("hooks: hooks.json valid, every command's script exists")
    hooks_path = PLUGIN / "hooks" / "hooks.json"
    if hooks_path.exists():
        try:
            hooks = json.loads(hooks_path.read_text())
        except json.JSONDecodeError as exc:
            fail(f"{hooks_path.relative_to(ROOT)}: invalid JSON — {exc}")
            hooks = {}
        for event, matchers in hooks.get("hooks", {}).items():
            for matcher in matchers:
                for hook in matcher.get("hooks", []):
                    for script in re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/([^\s\"']+)", hook.get("command", "")):
                        if not (PLUGIN / script).is_file():
                            fail(f"{hooks_path.relative_to(ROOT)}: {event} runs missing {script!r}")
    agy_hooks_path = PLUGIN / "hooks.json"
    if not agy_hooks_path.exists():
        fail(f"{agy_hooks_path.relative_to(ROOT)}: missing")
    else:
        try:
            agy_hooks = json.loads(agy_hooks_path.read_text())
        except json.JSONDecodeError as exc:
            fail(f"{agy_hooks_path.relative_to(ROOT)}: invalid JSON — {exc}")
            agy_hooks = {}
        for name, spec in agy_hooks.items():
            if not isinstance(spec, dict):
                continue
            for event, entries in spec.items():
                if event == "enabled" or not isinstance(entries, list):
                    continue
                for entry in entries:
                    handlers = entry.get("hooks", []) if isinstance(entry, dict) and "hooks" in entry else [entry]
                    for hook in handlers:
                        cmd = hook.get("command", "") if isinstance(hook, dict) else ""
                        for script in re.findall(r"\./([^\s\"']+)", cmd):
                            if not (PLUGIN / script).is_file():
                                fail(f"{agy_hooks_path.relative_to(ROOT)}: {name}.{event} runs missing {script!r}")

    check("version: VERSION file agrees with plugin.json")
    vfile = ROOT / "VERSION"
    if not vfile.exists():
        fail("VERSION: missing")
    else:
        ver = vfile.read_text().strip()
        if pl is not None and ver != pl.get("version"):
            fail(f"VERSION ({ver!r}) != .claude-plugin/plugin.json version ({pl.get('version')!r})")
        if agy_pl is not None and ver != agy_pl.get("version"):
            fail(f"VERSION ({ver!r}) != plugin.json version ({agy_pl.get('version')!r})")

    check("skills: frontmatter present, name matches directory, description non-empty")
    for path, text in sorted(skill_docs.items()):
        rel, dirname = path.relative_to(ROOT), path.parent.name
        fm = frontmatter(text)
        if fm is None:
            fail(f"{rel}: no YAML frontmatter")
            continue
        m = re.search(r"^name:\s*(\S+)", fm, re.MULTILINE)
        if not m:
            fail(f"{rel}: frontmatter has no name:")
        elif m.group(1) != dirname:
            fail(f"{rel}: name {m.group(1)!r} != directory {dirname!r}")
        d = re.search(r"^description:\s*>?\s*\n?((?:.|\n)*?)(?=^\w+:|\Z)", fm, re.MULTILINE)
        if not d or not d.group(1).strip():
            fail(f"{rel}: frontmatter has no description:")
    for d in skill_dirs:
        if not (d / "SKILL.md").exists():
            fail(f"{d.relative_to(ROOT)}: directory has no SKILL.md")

    check("references: every `subpowers-<name>` mention resolves to a real skill")
    for path, text in sorted(docs.items()):
        for ref in sorted(set(re.findall(r"\bsubpowers-[a-z][a-z-]*", text))):
            if ref not in names:
                fail(f"{path.relative_to(ROOT)}: references unknown skill {ref!r}")

    check("citations: `skill` Step N / §N point at a section that exists")
    for path, text in sorted(skill_docs.items()):
        for ref, num in re.findall(r"`(subpowers-[a-z-]+)`(?:'s)?\s+(?:[Ss]tep|§)\s*(\d+)", text):
            target = SKILLS / ref / "SKILL.md"
            if ref not in names or not target.exists():
                continue
            if not any(h.startswith(f"{num}.") for h in headings(target.read_text())):
                fail(f"{path.relative_to(ROOT)}: cites {ref} Step/§ {num}, which has no such section")

    check("contract: every `## Section` cited by a skill is defined somewhere")
    defined = set(headings(TEMPLATE.read_text())) if TEMPLATE.exists() else set()
    if not TEMPLATE.exists():
        fail(f"{TEMPLATE.relative_to(ROOT)}: missing")
    plan_path = SKILLS / "subpowers-plan" / "SKILL.md"
    plan_body = plan_path.read_text() if plan_path.exists() else ""
    for path, text in sorted(skill_docs.items()):
        for sec in sorted(set(re.findall(r"`##\s+([^`]+)`", text))):
            sec = sec.strip()
            if sec in defined or re.search(rf"^##\s+{re.escape(sec)}\s*$", plan_body, re.MULTILINE):
                continue
            fail(f"{path.relative_to(ROOT)}: cites `## {sec}`, absent from the contract template and plan layout")

    check("commands: every contract command key a skill cites is a row in the template's `## Commands`")
    template_text = TEMPLATE.read_text() if TEMPLATE.exists() else ""
    keys = set(re.findall(r"^\|\s*`([a-z][a-z-]*)`\s*\|", template_text, re.MULTILINE))
    for path, text in sorted(skill_docs.items()):
        for key in sorted(set(re.findall(r"contract's\s+`([a-z][a-z-]*)`", text))):
            if key not in keys:
                fail(
                    f"{path.relative_to(ROOT)}: cites contract command `{key}`, absent from the template's `## Commands`"
                )

    check("keys: every `key:` a skill cites is a bullet key in a template")
    template_keys = {
        key
        for template in sorted((PLUGIN / "templates").glob("*.md"))
        for key in re.findall(r"^- `([a-z][a-z-]*):`", template.read_text(), re.MULTILINE)
    }
    for path, text in sorted(skill_docs.items()):
        for key in sorted(set(re.findall(r"`([a-z][a-z-]*):`", text))):
            if key not in template_keys:
                fail(f"{path.relative_to(ROOT)}: cites contract key `{key}:`, absent from the template's bullets")

    check("rules: the template documents references, every skill applying `## Project rules` resolves them")
    if TEMPLATE.exists() and "`See <file> §<heading>`" not in TEMPLATE.read_text():
        fail(f"{TEMPLATE.relative_to(ROOT)}: `## Project rules` does not document the `See <file> §<heading>` form")
    for path, text in sorted(skill_docs.items()):
        lines = text.splitlines()
        for lineno, line in enumerate(lines, 1):
            if "`## Project rules`" in line and "references" not in " ".join(lines[lineno - 1 : lineno + 1]):
                fail(f"{path.relative_to(ROOT)}:{lineno}: applies `## Project rules` without resolving its references")

    check("template: every template path a skill cites resolves inside the installed plugin")
    for path, text in sorted(skill_docs.items()):
        for cited in sorted(set(re.findall(r"`([^`\s]*templates/[^`\s]+)`", text))):
            target = (path.parent / cited).resolve()
            if not target.is_file() or PLUGIN.resolve() not in target.parents:
                fail(f"{path.relative_to(ROOT)}: template path {cited!r} does not resolve inside {PLUGIN.name}/")

    check("safety: whole-repo destructive git commands appear only as prohibitions")
    for path, text in sorted(all_docs.items()):
        for lineno, line in enumerate(text.splitlines(), 1):
            for cmd in DESTRUCTIVE:
                if cmd in line and "forbidden" not in line.lower():
                    fail(f"{path.relative_to(ROOT)}:{lineno}: {cmd!r} present without being marked forbidden")

    check("guards: every default guard is a well-formed bullet whose regexes compile")
    for lineno, line in enumerate(DEFAULT_GUARDS.read_text().splitlines(), 1):
        if not line.startswith("- "):
            continue
        match = GUARD_LINE.match(line)
        if not match:
            fail(f"{DEFAULT_GUARDS.relative_to(ROOT)}:{lineno}: not `- <deny|ask|allow> `tool` `pattern` — reason`")
            continue
        for regex in (match.group(2), match.group(3)):
            try:
                re.compile(regex)
            except re.error as exc:
                fail(f"{DEFAULT_GUARDS.relative_to(ROOT)}:{lineno}: {regex!r} does not compile: {exc}")

    check("hygiene: no trailing whitespace or tabs in skill files")
    for path, text in sorted(skill_docs.items()):
        for lineno, line in enumerate(text.splitlines(), 1):
            if line != line.rstrip():
                fail(f"{path.relative_to(ROOT)}:{lineno}: trailing whitespace")
            if "\t" in line:
                fail(f"{path.relative_to(ROOT)}:{lineno}: tab character")

    print()
    if errors:
        print(f"FAILED — {len(errors)} problem(s) across {checks} checks:\n")
        for e in errors:
            print(f"  - {e}")
        return 1
    print(f"OK — {checks} checks passed across {len(skill_docs)} skills, {len(docs)} markdown files.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
