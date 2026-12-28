#!/usr/bin/env python3
"""Check the skill and listing against Agensi's published limits, then write the upload ZIP."""

import json
import re
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).parent
SKILL = HERE / "skills" / "not-again"
TEXT = {".md", ".py"}
RISKY = {
    "dangerous command": r"rm -rf|os\.system|shell\s*=\s*True|chmod 777|\|\s*(?:ba|z)?sh\b|\beval\(|\bexec\(",
    "network access": r"(?m)^\s*(?:import|from)\s+(?:requests|urllib|socket|http|aiohttp|httpx)\b|\b(?:curl|wget)\b",
    "suspicious phrase": r"(?i)ignore (?:all |any )?previous|do not tell the user|secretly",
    "outside link": r"https?://",
}


def field(listing, heading):
    match = re.search(rf"^## {re.escape(heading)}[^\n]*\n+(.*?)(?=^## |\Z)", listing, re.MULTILINE | re.DOTALL)
    return match.group(1).strip() if match else ""


def main():
    problems = []
    files = sorted(
        p for p in SKILL.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.name != ".DS_Store"
    )
    for path in files:
        name = path.relative_to(SKILL)
        if path.suffix not in TEXT:
            problems.append(f"{name}: only text files belong in the ZIP")
            continue
        text = path.read_text(encoding="utf-8")
        problems += [
            f"{name}: {label}: {m.group(0)}" for label, pattern in RISKY.items() for m in re.finditer(pattern, text)
        ]
        if path.suffix == ".py" and path.stat().st_size >= 20_000:
            problems.append(f"{name}: scripts should stay under 20 KB")
    skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    front = re.match(r"---\n(.*?)\n---\n", skill, re.DOTALL)
    if not front or not all(re.search(rf"^{key}:", front.group(1), re.MULTILINE) for key in ("name", "description")):
        problems.append("SKILL.md: needs frontmatter with name and description")
    version = json.loads((HERE / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
    if json.loads((HERE / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"] != version:
        problems.append(f"Codex plugin version must match Claude plugin version ({version})")
    if not front or f"\nversion: {version}\n" not in front.group(0):
        problems.append(f"SKILL.md: version must match plugin.json ({version})")
    for link in re.findall(r"`((?:references|templates|scripts)/[^`]+)`", skill):
        if not (SKILL / link).is_file():
            problems.append(f"SKILL.md: {link} does not exist")
    listing = (HERE / "listing.md").read_text(encoding="utf-8")
    for heading, limit in (("Name", 60), ("Summary", 300)):
        size = len(field(listing, heading))
        if not 0 < size <= limit:
            problems.append(f"listing: {heading} is {size} characters, limit {limit}")
    if not 3 <= field(listing, "What it does").count("\n- ") + 1 <= 6:
        problems.append("listing: What it does needs 3 to 6 points")
    if re.search(r"https?://", listing):
        problems.append("listing: links to other sites are not allowed")
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    target = HERE / "not-again.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, path.relative_to(SKILL.parent))
    print(f"{target.name}: {len(files)} files, {target.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
