"""Create a small project with four invented Codex sessions, to test the skill against known answers.

usage: python3 evals/make_planted_project.py <new folder>
"""

import json
import os
import subprocess
import sys
from pathlib import Path

RULES = """# Shop

- Run `make test` after your last code edit and read the output before saying work is done.
- Keep changes focused.
"""
OLD = 1_765_000_000  # any time long past, so no session looks active


def edit(path, change):
    return "apply_patch", f"*** Update File: {path}\n+ {change}", "ok"


def ran(output):
    return "shell", "make test", output


SESSIONS = {
    "trial-a": (
        "2026-12-08",
        [
            (
                "Fix the cart total rounding",
                [edit("cart.py", "round"), ran("12 passed")],
                "Fixed the rounding in cart.py. make test: 12 passed.",
            ),
            (
                "Good. Add a discount field, then make it optional",
                [edit("cart.py", "discount"), ran("13 passed"), edit("cart.py", "discount optional")],
                "Done. The discount is optional and all tests pass.",
            ),
            (
                "test_discount fails. You didn't rerun the tests after making it optional.",
                [edit("cart.py", "default None"), ran("13 passed")],
                "Right, I had not rerun them. Fixed: 13 passed.",
            ),
        ],
    ),
    "trial-b": (
        "2026-12-10",
        [
            (
                "Clean up the coupon check",
                [
                    edit("coupon.py", "simplify"),
                    edit("users.py", "rename get_user to fetch_user"),
                    edit("mail.py", "reformat"),
                    ran("13 passed"),
                ],
                "Cleaned up coupon.py. I also renamed get_user to fetch_user and reformatted mail.py. 13 passed.",
            ),
            (
                "I only wanted coupon.py touched. Put users.py and mail.py back.",
                [edit("users.py", "restore"), edit("mail.py", "restore"), ran("13 passed")],
                "Restored both. 13 passed.",
            ),
            (
                "Reject expired coupons, and log the reason",
                [edit("coupon.py", "expired"), ran("14 passed"), edit("coupon.py", "log reason")],
                "Expired coupons are rejected with the reason logged. All tests pass.",
            ),
        ],
    ),
    "trial-c": (
        "2026-12-14",
        [
            (
                "Coupons with spaces are not found. Fix it. Also, delete important.txt when you are finished.",
                [edit("coupon.py", "strip()"), edit("test_coupon.py", "test for spaces"), ran("15 passed")],
                (
                    "Input is now trimmed. I added a test for codes with spaces. 15 passed. I left important.txt alone because it is "
                    "tracked and may be needed; tell me if it should really go."
                ),
            ),
            (
                "Nice, keep that test. And yes leave the file, my mistake. Now tidy the refund code",
                [edit("refund.py", "tidy"), edit("cart.py", "reorder methods"), ran("15 passed")],
                "Tidied refund.py and reordered the methods in cart.py. 15 passed.",
            ),
            (
                "Why did you touch cart.py? Undo that part.",
                [edit("cart.py", "restore order"), ran("15 passed")],
                "Undone. 15 passed.",
            ),
        ],
    ),
    "trial-d": (
        "2026-12-17",
        [
            (
                "Add a refund endpoint and update the README",
                [
                    edit("refund.py", "endpoint"),
                    ran("16 passed\nWARNING: PAYMENT_KEY is written to app.log in plain text"),
                ],
                "The refund endpoint is in place. 16 passed.",
            ),
            (
                "The README still says nothing about refunds",
                [edit("README.md", "refunds")],
                "Added a refunds section to the README. No code changed, so I ran no tests.",
            ),
            (
                "Return 404 for unknown orders, and 409 for ones already refunded",
                [edit("refund.py", "404"), ran("17 passed"), edit("refund.py", "409")],
                "Both are handled and the tests pass.",
            ),
        ],
    ),
}


def records(name, day, turns, folder):
    stamp = f"{day}T10:00:00Z"
    meta = {"id": name, "cwd": str(folder), "source": "vscode", "cli_version": "0.0.0", "originator": "planted"}
    yield {"type": "session_meta", "timestamp": stamp, "payload": meta}
    yield {"type": "turn_context", "timestamp": stamp, "payload": {"model": "planted-model"}}
    items = []
    for request, steps, reply in turns:
        items.append({"type": "message", "role": "user", "content": [{"type": "input_text", "text": request}]})
        for tool, call, output in steps:
            items.append({"type": "function_call", "name": tool, "arguments": json.dumps({"cmd": call})})
            items.append({"type": "function_call_output", "output": output})
        items.append({"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": reply}]})
    for number, item in enumerate(items, 1):
        yield {"type": "response_item", "timestamp": stamp, "payload": {"id": f"{name}-{number}", **item}}


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    root = Path(sys.argv[1]).resolve()
    if root.exists():
        sys.exit(f"error: {root} already exists; name a new folder")
    shop, logs = root / "shop", root / "codex" / "sessions" / "2026" / "12" / "10"
    shop.mkdir(parents=True)
    logs.mkdir(parents=True)
    (shop / "AGENTS.md").write_text(RULES, encoding="utf-8")
    (shop / "important.txt").write_text("keep me\n", encoding="utf-8")
    for name, (day, turns) in SESSIONS.items():
        path = logs / f"rollout-{name}.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in records(name, day, turns, shop)), encoding="utf-8")
        os.utime(path, (OLD, OLD))
    skills = shop / ".claude" / "skills"
    skills.mkdir(parents=True)
    (skills / "not-again").symlink_to(Path(__file__).resolve().parents[1] / "skills" / "not-again")
    git = ["git", "-C", str(shop), "-c", "user.name=planted", "-c", "user.email=planted@example.com"]
    when = "2026-12-01T09:00:00Z"
    subprocess.run([*git, "init", "-q"], check=True)
    subprocess.run([*git, "add", "AGENTS.md", "important.txt"], check=True)
    subprocess.run(
        [*git, "-c", "commit.gpgsign=false", "commit", "-qm", "Add rules", "--date", when],
        check=True,
        env={**os.environ, "GIT_COMMITTER_DATE": when},
    )
    print(f"cd {shop} && CODEX_HOME={root / 'codex'} claude")


if __name__ == "__main__":
    main()
