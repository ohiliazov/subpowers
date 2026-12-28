import contract
import pytest
from decide import decide

HOUR = 3600


@pytest.fixture
def full(draft):
    return contract.complete(draft)


def run(full, *statuses, **changes):
    items = [
        {"id": str(n), "title": f"Item {n}", "status": status, "closed": n if status not in ("todo", "doing") else None}
        for n, status in enumerate(statuses, 1)
    ]
    base = {
        "status": "running",
        "stop_reason": None,
        "started": 0,
        "paused": 0,
        "baseline": True,
        "goal_met": False,
        "source": {"state": "open", "note": "", "empty_looks": 0},
        "stop_asked": None,
        "items": items,
    }
    return {**base, **changes}


def source(state, looks=0, note=""):
    return {"state": state, "note": note, "empty_looks": looks}


def limits(full, **stop):
    return {**full, "stop": {**full["stop"], **stop}}


def test_open_work_continues_with_the_next_step(full):
    for statuses, words in ((["todo"], "Item 1"), (["shipped", "doing"], "Item 2"), ([], "todo.txt")):
        answer = decide(full, run(full, *statuses), now=10)
        assert not answer.stop
        assert words in answer.text


def test_the_baseline_comes_first(full):
    answer = decide(full, run(full, "todo", baseline=False), now=10)
    assert not answer.stop
    assert "baseline" in answer.text


@pytest.mark.parametrize(
    "stop, statuses, changes, words",
    [
        ({}, ["todo"], {"stop_asked": "Enough for today"}, "Enough for today"),
        ({}, ["todo"], {"intact": False}, "contract"),
        ({}, ["todo"], {"source": source("unreachable", note="401 from Jira")}, "401 from Jira"),
        ({"goal_check": "make goal"}, ["todo"], {"goal_met": True}, "make goal"),
        ({}, ["shipped"], {"source": source("empty", 1)}, "no work left"),
        ({"max_items": 2}, ["shipped", "failed", "todo"], {}, "2 items"),
        ({"max_hours": 2}, ["todo"], {"now": 2 * HOUR}, "2 hours"),
        ({}, ["shipped", "failed", "blocked", "failed", "todo"], {}, "3 items in a row"),
        ({}, ["shipped", "blocked"], {"source": source("empty", 1)}, "waits for you"),
        ({"source_empty": False}, ["shipped"], {"source": source("empty", 3)}, "3 times"),
    ],
)
def test_each_stop_condition(full, stop, statuses, changes, words):
    now, intact = changes.pop("now", 10), changes.pop("intact", True)
    terms = limits(full, **stop)
    answer = decide(terms, run(terms, *statuses, **changes), now, intact)
    assert answer.stop
    assert words in answer.text


def test_time_away_does_not_count(full):
    terms = limits(full, max_hours=2)
    assert not decide(terms, run(terms, "todo", paused=10 * HOUR), now=11 * HOUR).stop
    assert decide(terms, run(terms, "todo", paused=10 * HOUR), now=12 * HOUR).stop


def test_a_shipped_item_starts_the_count_again(full):
    assert not decide(full, run(full, "failed", "failed", "shipped", "failed", "todo"), now=10).stop


def test_progress_is_judged_in_the_order_items_closed(full):
    state = run(full, "failed", "failed", "shipped", "failed", "todo")
    state["items"][2]["closed"] = 0
    assert decide(full, state, now=10).stop


def test_blocked_items_wait_while_other_work_is_left(full):
    assert not decide(full, run(full, "blocked", "todo"), now=10).stop


def test_an_empty_source_with_open_items_continues(full):
    assert not decide(full, run(full, "todo", source=source("empty", 1)), now=10).stop


def test_a_source_that_may_refill_is_read_again(full):
    terms = limits(full, source_empty=False)
    answer = decide(terms, run(terms, "shipped", source=source("empty", 1)), now=10)
    assert not answer.stop


def test_a_stopped_run_keeps_its_reason(full):
    answer = decide(full, run(full, "todo", status="stopped", stop_reason="It was enough"), now=10)
    assert answer.stop and answer.text == "It was enough"
