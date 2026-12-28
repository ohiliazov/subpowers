from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

CONTRACTS = (Path(".claude") / "subpowers.md", Path(".agents") / "subpowers.md")
FOLDER = Path(".subpowers")
PROFILE = FOLDER / "profile.md"
OLD_PROFILE = Path("docs/subpowers/profile.md")
HOOKS = Path(__file__).resolve().parent
CORE = HOOKS / "core.md"
ADHD_REPLY = HOOKS / "reply-adhd.md"
SETTINGS = {"reply": "plain", "language": "English", "questions": "3"}

_AGY_KEYS = (
    "hookEventName",
    "conversationId",
    "toolCall",
    "workspacePaths",
    "invocationNum",
    "continuationActive",
    "transcriptPath",
)


def is_agy(payload: dict) -> bool:
    return any(key in payload for key in _AGY_KEYS) or bool(
        os.environ.get("PLUGIN_ROOT") and not os.environ.get("CLAUDE_PLUGIN_ROOT")
    )


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=root, check=True, capture_output=True, text=True, errors="replace"
    ).stdout.strip()


def repo_root(payload: dict) -> Path | None:
    candidates = [
        os.environ.get("CLAUDE_PROJECT_DIR"),
        payload.get("cwd"),
        *(payload.get("workspacePaths") or []),
    ]
    starts = [c for c in candidates if c] or [os.getcwd()]
    for start in starts:
        try:
            return Path(git(Path(start), "rev-parse", "--show-toplevel"))
        except (subprocess.CalledProcessError, FileNotFoundError, NotADirectoryError):
            continue
    return None


def main_checkout(root: Path) -> Path:
    """The repository's first worktree: git ignores `.subpowers/`, so a linked worktree has none of its own."""
    first = git(root, "worktree", "list", "--porcelain").split("\n\n")[0].splitlines()
    return root if "bare" in first else Path(first[0].removeprefix("worktree "))


def prepare(main: Path) -> None:
    """Make `.subpowers/`, ignored by git from the first file on. A `.gitignore` the owner changed stays as it is."""
    folder = main / FOLDER
    folder.mkdir(exist_ok=True)
    if not (folder / ".gitignore").exists():
        (folder / ".gitignore").write_text("*\n")


def contract(root: Path) -> str:
    for rel in CONTRACTS:
        path = root / rel
        if path.is_file():
            return path.read_text()
    return ""


def section(text: str, name: str) -> str | None:
    found = re.search(rf"^## {name}\s*$(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    return found.group(1) if found else None


WRITES = {
    "Edit": ("file_path", "new_string"),
    "Write": ("file_path", "content"),
    "NotebookEdit": ("notebook_path", "new_source"),
    "edit_file": ("Path", "Replacement"),
    "write_file": ("Path", "Content"),
}


def written(tool: str, inputs: dict) -> tuple[str, str]:
    path_key, text_key = WRITES[tool]
    added = inputs.get(text_key)
    if added is None and isinstance(inputs.get("Edits"), list):
        added = "\n".join(str(edit.get("Replacement", "")) for edit in inputs["Edits"] if isinstance(edit, dict))
    return unquote(str(inputs.get(path_key) or "")), str(added or "")


def unquote(raw: str) -> str:
    if raw.startswith('"'):
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return raw.strip('"')
    return raw


def profile_path(root: Path | None) -> Path | None:
    candidates = [main_checkout(root) / PROFILE] if root else []
    candidates.append(Path.home() / ".config" / "subpowers" / "profile.md")
    return next((path for path in candidates if path.is_file()), None)


def profile_value(text: str, key: str) -> str | None:
    found = re.search(rf"^{key}:\s*(.+?)\s*$", text, re.MULTILINE)
    return found.group(1) if found else None


def setting(root: Path | None, key: str) -> str:
    path = profile_path(root)
    return (profile_value(path.read_text(), key) if path else None) or SETTINGS[key]


def question_limit(root: Path | None) -> int:
    raw = setting(root, "questions")
    return int(raw) if raw.isdigit() and 1 <= int(raw) <= 3 else 3


def render_core(root: Path | None) -> str:
    text = CORE.read_text().replace("{{language}}", setting(root, "language"))
    text = text.replace("{{questions}}", str(question_limit(root))).strip()
    if setting(root, "reply") == "adhd":
        text += "\n\n" + ADHD_REPLY.read_text().strip()
    return text


def blocks(entry: dict) -> list:
    content = (entry.get("message") or {}).get("content")
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    return content if isinstance(content, list) else []


def real_user(entry: dict) -> bool:
    if entry.get("type") != "user" or entry.get("isMeta"):
        return False
    return any(isinstance(block, dict) and block.get("type") == "text" for block in blocks(entry))


def texts(entry: dict) -> str:
    return "\n".join(
        block.get("text", "") for block in blocks(entry) if isinstance(block, dict) and block.get("type") == "text"
    )


def agy_text(entry: dict) -> str:
    for key in ("response", "modified_response", "content", "text", "user_input", "input"):
        value = entry.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return ""


def entries(transcript: Path) -> list[dict]:
    found = []
    for line in transcript.read_text(errors="replace").splitlines():
        try:
            found.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return found


def said(transcript: Path) -> str:
    """What the assistant has written to the user since their last message."""
    items = entries(transcript)
    if any(entry.get("type") in ("USER_INPUT", "PLANNER_RESPONSE") for entry in items):
        starts = [i for i, entry in enumerate(items) if entry.get("type") == "USER_INPUT"]
        found = [agy_text(e) for e in items[starts[-1] + 1 if starts else 0 :] if e.get("type") == "PLANNER_RESPONSE"]
    else:
        starts = [i for i, entry in enumerate(items) if real_user(entry)]
        found = [texts(e) for e in items[starts[-1] + 1 if starts else 0 :] if e.get("type") == "assistant"]
    return "\n\n".join(text for text in found if text)
