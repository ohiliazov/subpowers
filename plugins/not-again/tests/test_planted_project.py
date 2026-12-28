"""The planted sessions must keep giving the counts that the README promises."""

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]
READER = ROOT / "skills" / "not-again" / "scripts" / "transcripts.py"


def test_planted_sessions_are_readable(tmp_path):
    made = tmp_path / "planted"
    maker = [sys.executable, str(ROOT / "evals" / "make_planted_project.py"), str(made)]
    subprocess.run(maker, check=True, capture_output=True)
    env = {**os.environ, "CODEX_HOME": str(made / "codex"), "CLAUDE_CONFIG_DIR": str(tmp_path / "none")}
    listing = [sys.executable, str(READER), "list", "--project", str(made / "shop"), "--json"]
    rows = json.loads(subprocess.run(listing, check=True, capture_output=True, text=True, env=env).stdout)
    assert [(r["session"], r["human_turns"], r["maybe_active"]) for r in rows] == [
        (f"trial-{x}", 3, False) for x in "abcd"
    ]
    assert subprocess.run(maker, capture_output=True, check=False).returncode == 1
