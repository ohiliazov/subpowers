from __future__ import annotations

import pytest

LEAKS = ("CLAUDE_PROJECT_DIR", "CLAUDE_PLUGIN_ROOT", "SUBPOWERS_REVIEW_CHILD")


@pytest.fixture(autouse=True)
def hermetic_hook_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in LEAKS:
        monkeypatch.delenv(name, raising=False)
