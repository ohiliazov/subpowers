from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import NamedTuple

CONTRACTS = (Path(".claude") / "subpowers.md", Path(".agents") / "subpowers.md")
PROFILE = Path("docs/subpowers/profile.md")
HOOKS = Path(__file__).resolve().parent
CORE = HOOKS / "core.md"
ADHD_REPLY = HOOKS / "reply-adhd.md"
SETTINGS = {"reply": "plain", "language": "English", "questions": "3"}
CHILD_ENV = "SUBPOWERS_REVIEW_CHILD"
TURN_LIMIT = 40_000
TOOL_LIMIT = 4_000
SKILL_PATH = re.compile(r"skills/(subpowers-[a-z]+(?:-[a-z]+)*)")
SKILL_CALL = re.compile(r'"skill": "(?:[\w-]+:)?(subpowers-[a-z]+(?:-[a-z]+)*)"')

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


def is_review_child() -> bool:
    return bool(os.environ.get(CHILD_ENV))


def git(root: Path, *args: str, env: dict[str, str] | None = None) -> str:
    return subprocess.run(
        ["git", *args], cwd=root, env=env, check=True, capture_output=True, text=True, errors="replace"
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


def has_contract(root: Path) -> bool:
    return any((root / rel).is_file() for rel in CONTRACTS)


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
    candidates = [root / PROFILE] if root else []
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


def fingerprint(root: Path) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        index = Path(tmp) / "index"
        real = root / git(root, "rev-parse", "--git-path", "index")
        if real.is_file():
            shutil.copyfile(real, index)
        env = {**os.environ, "GIT_INDEX_FILE": str(index)}
        git(root, "add", "-A", env=env)
        return git(root, "write-tree", env=env)


def state(root: Path, name: str) -> Path:
    return root / git(root, "rev-parse", "--git-path", "subpowers") / name


def read_state(root: Path, name: str) -> str:
    path = state(root, name)
    return path.read_text().strip() if path.is_file() else ""


def write_state(root: Path, name: str, value: str) -> None:
    path = state(root, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value + "\n")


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


def render(block: dict) -> str | None:
    if block.get("type") == "text":
        return f"[assistant message]\n{block.get('text', '')}"
    if block.get("type") == "tool_use":
        inputs = json.dumps(block.get("input", {}), ensure_ascii=False)[:TOOL_LIMIT]
        return f"[tool {block.get('name')}]\n{inputs}"
    return None


def agy_text(entry: dict) -> str:
    for key in ("response", "modified_response", "content", "text", "user_input", "input"):
        value = entry.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return ""


def render_agy_entry(entry: dict) -> list[str]:
    parts = []
    if text := agy_text(entry):
        parts.append(f"[assistant message]\n{text}")
    for call in entry.get("tool_calls") or []:
        if isinstance(call, dict):
            inputs = json.dumps(call.get("args", {}), ensure_ascii=False)[:TOOL_LIMIT]
            parts.append(f"[tool {call.get('name')}]\n{inputs}")
    return parts


class Turn(NamedTuple):
    user: str = ""
    previous: str = ""
    turn: str = ""
    said: str = ""
    skills: frozenset[str] = frozenset()


def entries(transcript: Path) -> list[dict]:
    found = []
    for line in transcript.read_text(errors="replace").splitlines():
        try:
            found.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return found


def skills_in(items: list[dict]) -> frozenset[str]:
    raw = json.dumps(items, ensure_ascii=False)
    return frozenset(SKILL_PATH.findall(raw) + SKILL_CALL.findall(raw))


def agy_turn(items: list[dict]) -> Turn:
    starts = [i for i, entry in enumerate(items) if entry.get("type") == "USER_INPUT"]
    start = starts[-1] if starts else -1
    before = starts[-2] if len(starts) > 1 else -1
    previous = [agy_text(e) for e in items[before + 1 : max(start, 0)] if e.get("type") == "PLANNER_RESPONSE"]
    tail = items[start + 1 :]
    parts = [rendered for e in tail if e.get("type") == "PLANNER_RESPONSE" for rendered in render_agy_entry(e)]
    said = [agy_text(e) for e in tail if e.get("type") == "PLANNER_RESPONSE"]
    return Turn(
        agy_text(items[start]) if start >= 0 else "",
        "\n\n".join(p for p in previous if p),
        "\n\n".join(parts)[-TURN_LIMIT:],
        "\n\n".join(s for s in said if s),
        skills_in(tail),
    )


def read_turn(transcript: Path) -> Turn:
    items = entries(transcript)
    if any(entry.get("type") in ("USER_INPUT", "PLANNER_RESPONSE") for entry in items):
        return agy_turn(items)
    starts = [i for i, entry in enumerate(items) if real_user(entry)]
    start = starts[-1] if starts else -1
    before = starts[-2] if len(starts) > 1 else -1
    previous = [texts(e) for e in items[before + 1 : max(start, 0)] if e.get("type") == "assistant"]
    tail = items[start + 1 :]
    parts = [
        rendered
        for entry in tail
        if entry.get("type") == "assistant"
        for block in blocks(entry)
        if isinstance(block, dict) and (rendered := render(block))
    ]
    said = [texts(e) for e in tail if e.get("type") == "assistant"]
    return Turn(
        texts(items[start]) if start >= 0 else "",
        "\n\n".join(p for p in previous if p),
        "\n\n".join(parts)[-TURN_LIMIT:],
        "\n\n".join(s for s in said if s),
        skills_in(tail),
    )
