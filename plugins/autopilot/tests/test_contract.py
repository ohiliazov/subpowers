import contract
import pytest


def test_a_short_draft_gets_safe_defaults(draft):
    full = contract.complete(draft)
    assert full["allowed"] == []
    assert full["stop"] == {
        "goal_check": None,
        "source_empty": True,
        "max_items": None,
        "max_hours": None,
        "no_progress_items": 3,
        "blocked_on_owner": True,
    }


@pytest.mark.parametrize(
    "change, named",
    [
        ({"goal": " "}, "goal"),
        ({"job": "party"}, "job"),
        ({"source": {"kind": "fax", "location": "x"}}, "source.kind"),
        ({"source": {"kind": "jira"}}, "source.location"),
        ({"source": "todo.txt"}, "source"),
        ({"source": {"kind": "backlog", "location": "/etc/passwd"}}, "source.location"),
        ({"checks": []}, "checks"),
        ({"checks": [""]}, "checks"),
        ({"checks": "make test"}, "checks"),
        ({"allowed": ["deploy"]}, "deploy"),
        ({"allowed": "push"}, "allowed"),
        ({"surprise": 1}, "surprise"),
        ({"source": {"kind": "file", "location": "x", "extra": 1}}, "extra"),
        ({"stop": {"max_item": 3}}, "max_item"),
        ({"stop": {"max_items": 0}}, "max_items"),
        ({"stop": {"max_items": True}}, "max_items"),
        ({"stop": {"max_items": 2.5}}, "max_items"),
        ({"stop": {"max_hours": -1}}, "max_hours"),
        ({"stop": {"max_hours": float("nan")}}, "max_hours"),
        ({"stop": {"no_progress_items": None}}, "no_progress_items"),
        ({"stop": {"no_progress_items": 0}}, "no_progress_items"),
        ({"stop": {"blocked_on_owner": False}}, "blocked_on_owner"),
        ({"stop": {"goal_check": ""}}, "goal_check"),
        ({"stop": {"source_empty": "yes"}}, "source_empty"),
        ({"stop": []}, "stop"),
    ],
)
def test_a_bad_field_is_refused_by_name(draft, change, named):
    with pytest.raises(contract.Invalid) as error:
        contract.complete({**draft, **change})
    assert named in str(error.value)


def test_every_problem_is_reported_at_once(draft):
    with pytest.raises(contract.Invalid) as error:
        contract.complete({**draft, "goal": "", "job": "party"})
    assert "goal" in str(error.value) and "job" in str(error.value)


def test_a_list_is_not_a_contract():
    with pytest.raises(contract.Invalid):
        contract.complete([])


def test_findings_need_no_location(draft):
    full = contract.complete({**draft, "job": "full-auto", "source": {"kind": "findings"}})
    assert full["source"] == {"kind": "findings", "location": ""}


def test_the_digest_follows_every_field_and_not_the_order(draft):
    full = contract.complete(draft)
    assert contract.digest(full) == contract.digest(dict(reversed(list(full.items()))))
    for change in ({"goal": "Other"}, {"allowed": ["push"]}, {"stop": {**full["stop"], "max_items": 4}}):
        assert contract.digest({**full, **change}) != contract.digest(full)


def test_the_summary_shows_what_the_owner_agrees_to(draft):
    text = contract.summary(contract.complete({**draft, "allowed": ["push"], "stop": {"max_hours": 2}}))
    for part in ("The todo list is done", "todo.txt", "test -f app.txt", "push", "2 hours", "3 items in a row"):
        assert part in text
    assert "nothing leaves this computer" in contract.summary(contract.complete(draft))


@pytest.mark.parametrize("kind", ["backlog", "active"])
def test_the_owners_lists_have_a_fixed_place(draft, kind):
    full = contract.complete({**draft, "source": {"kind": kind}})
    assert full["source"]["location"] == f".subpowers/{kind}.md"
    assert contract.complete(full) == full
